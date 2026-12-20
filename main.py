"""TuffLauncher: opens the window and gives the page an `Api` to call.

In the page, every public method below is available as
`window.pywebview.api.<name>(...)`, which returns a Promise.
"""

import functools
import os
import sys
import webbrowser
from pathlib import Path

import webview

from backend import (blocks, content, defaults, instances, migrate, modpack, modrinth, modrinth_app, paths,
                     presets, prism, settings, updates, versions)
from backend.tasks import TaskRunner, friendly_error


def api_call(method):
    """Wrap every result as {ok, data} or {ok: false, error} so the page
    always gets a readable message instead of a Python traceback."""
    @functools.wraps(method)
    def wrapper(*args, **kwargs):
        try:
            return {"ok": True, "data": method(*args, **kwargs)}
        except Exception as error:
            return {"ok": False, "error": friendly_error(error)}
    return wrapper


class Api:
    # Attributes start with _ so pywebview doesn't expose them to the page.
    def __init__(self):
        self._window = None
        self._tasks = TaskRunner()

    def _attach(self, window):
        self._window = window
        self._tasks.attach(window)

    # ---------- app state ----------

    @api_call
    def get_state(self):
        migrate.cleanup()  # finish removing old Modrinth copies, if possible
        return {
            "instances": instances.list_instances(),
            "settings": settings.load(),
            "account": self._account(),
            "backend": settings.backend(),
            "prism": {"installed": prism.is_installed(), "version": prism.PRISM_VERSION},
            "modrinth": {"installed": modrinth_app.is_installed(), "version": modrinth_app.APP_VERSION,
                         "other_running": modrinth_app.other_copy_running()},
        }

    @staticmethod
    def _account():
        if settings.backend() == "modrinth":
            try:
                return modrinth_app.signed_in_account()
            except Exception:
                return None
        return prism.signed_in_account()

    @api_call
    def get_account(self):
        return self._account()

    @api_call
    def switch_backend(self, target):
        """Move everything to the other launcher, in the background."""
        name = {"prism": "Prism Launcher", "modrinth": "the Modrinth App"}.get(target, target)
        return self._tasks.start(f"Switching to {name}", lambda report: migrate.switch(target, report))

    # ---------- instances ----------

    @api_call
    def list_instances(self):
        return instances.list_instances()

    @api_call
    def get_instance(self, instance_id):
        return instances.get_instance(instance_id)

    @api_call
    def create_instance(self, data):
        """Create the instance, copy in your defaults, then (in the background)
        install any presets picked. Returns {instance, task}; task is None
        when there was nothing to install. On the Modrinth App the whole
        thing runs in the background (it waits for you to confirm there),
        so instance is None and the task's result has the new id."""
        if settings.backend() == "modrinth":
            def job(report):
                inst = instances.create_instance(
                    name=data.get("name", ""), mc_version=data.get("mc_version"),
                    loader=data.get("loader", "vanilla"), loader_version=data.get("loader_version") or None,
                    icon_path=data.get("icon_path") or None, icon_data=data.get("icon_data") or None, report=report)
                if data.get("use_defaults") and defaults.has_any():
                    defaults.apply_to_instance(inst["id"], backup=False)
                if data.get("presets"):
                    presets.install(inst["id"], data["presets"], report)
                return {"instance": inst["id"]}
            return {"instance": None, "task": self._tasks.start(f"Creating {data.get('name', '')}", job)}
        inst = instances.create_instance(
            name=data.get("name", ""),
            mc_version=data.get("mc_version"),
            loader=data.get("loader", "vanilla"),
            loader_version=data.get("loader_version") or None,
            icon_path=data.get("icon_path") or None,
            icon_data=data.get("icon_data") or None,
        )
        if data.get("use_defaults") and defaults.has_any():
            defaults.apply_to_instance(inst["id"], backup=False)
        task = None
        if data.get("presets"):
            task = self._tasks.start(f"Adding presets to {inst['name']}",
                                     lambda report: presets.install(inst["id"], data["presets"], report))
        return {"instance": inst, "task": task}

    @api_call
    def pick_mrpack(self):
        chosen = self._window.create_file_dialog(
            webview.FileDialog.OPEN, file_types=("Modrinth modpacks (*.mrpack)",))
        return str(chosen[0]) if chosen else None

    @api_call
    def import_mrpack(self, path, use_defaults=True):
        """Create a new instance from a .mrpack file, in the background."""
        def job(report):
            instance_id = modpack.create_from_file(Path(path), report)
            if use_defaults and defaults.has_any():
                # The pack's own configs matter for it to work, so only add
                # config files the pack doesn't already have.
                defaults.apply_to_instance(instance_id, overwrite_config=False, backup=False)
            return {"instance": instance_id}
        return self._tasks.start(f"Importing {Path(path).stem}", job)

    @api_call
    def install_modpack(self, instance_id, project_id, title):
        """Turn an existing instance into a Modrinth modpack, in the background."""
        return self._tasks.start(f"Installing {title}",
                                 lambda report: modpack.install_from_modrinth(instance_id, project_id, report))

    @api_call
    def update_instance(self, instance_id, data):
        return instances.update_settings(
            instance_id,
            name=data.get("name"),
            min_memory=data.get("min_memory"),
            max_memory=data.get("max_memory"),
            override_memory=data.get("override_memory"),
            jvm_args=data.get("jvm_args"),
        )

    @api_call
    def delete_instance(self, instance_id):
        instances.delete_instance(instance_id)
        settings.forget_instance(instance_id)

    @api_call
    def pick_image(self):
        """Show a file picker. Returns {path, preview} or None if cancelled."""
        chosen = self._window.create_file_dialog(
            webview.FileDialog.OPEN, file_types=("Images (*.png;*.jpg;*.jpeg;*.gif;*.webp)",))
        if not chosen:
            return None
        path = Path(chosen[0])
        return {"path": str(path), "preview": instances.image_data_url(path)}

    @api_call
    def set_instance_icon(self, instance_id, image_path):
        return instances.set_icon(instance_id, image_path)

    @api_call
    def set_instance_icon_data(self, instance_id, data_url):
        """Save an icon made with the icon maker."""
        return instances.set_icon_from_data_url(instance_id, data_url)

    @api_call
    def get_blocks(self):
        """Block pictures for the icon maker. The first call may take a few
        seconds if the textures have to be fetched."""
        return blocks.block_list()

    @api_call
    def open_instance_folder(self, instance_id):
        instances.open_in_file_manager(instances.game_dir(instance_id))

    @api_call
    def open_data_folder(self):
        instances.open_in_file_manager(paths.data_dir())

    @api_call
    def list_worlds(self, instance_id):
        return instances.list_worlds(instance_id)

    # ---------- versions for the "create instance" form ----------

    @api_call
    def minecraft_versions(self, include_snapshots=False):
        return versions.minecraft_versions(include_snapshots)

    @api_call
    def loader_versions(self, loader, mc_version):
        return versions.loader_versions(loader, mc_version)

    # ---------- content: mods, resource packs, shaders ----------
    # content_type is a Modrinth project type: mod, resourcepack, shader (or modpack for search)

    @api_call
    def list_content(self, instance_id, content_type):
        return content.list_content(instance_id, content_type)

    @api_call
    def set_content_enabled(self, instance_id, content_type, file_name, enabled):
        return content.set_enabled(instance_id, content_type, file_name, enabled)

    @api_call
    def delete_content(self, instance_id, content_type, file_name):
        content.delete(instance_id, content_type, file_name)

    @api_call
    def search_content(self, instance_id, content_type, query, offset=0):
        """Search Modrinth for things that fit this instance. Modpacks aren't
        filtered by version, since installing one changes the version."""
        info = instances.get_instance(instance_id)
        mc = None if content_type == "modpack" else info["mc_version"]
        result = modrinth.search(query, content_type, mc, info["loader"], offset)
        installed = content.installed_project_ids(instance_id)
        current_pack = (info.get("modpack") or {}).get("project_id")
        for hit in result["hits"]:
            hit["installed"] = hit["project_id"] in installed or hit["project_id"] == current_pack
        return result

    @api_call
    def install_content(self, instance_id, content_type, project_id, title):
        """Starts in the background; returns a task id."""
        return self._tasks.start(f"Installing {title}",
                                 lambda report: content.install(instance_id, content_type, [project_id], report))

    # ---------- Modrinth project pages ----------

    @api_call
    def project_page(self, project_id, instance_id):
        """Everything for a project's page, plus whether it's installed here."""
        project = modrinth.get_project(project_id)
        members = modrinth.get_members(project["id"])
        organization = None
        if project.get("organization"):
            try:
                organization = modrinth.get_organization(project["organization"])
            except OSError:
                pass
        content_type = project.get("project_type")
        installed = None
        if content_type in content.TYPES:
            item = next((i for i in content.installed_items(instance_id, content_type)
                         if i["project_id"] == project["id"]), None)
            if item:
                installed = {"version_id": item["version_id"], "version_number": item["version_number"],
                             "file": item["file"], "enabled": item["enabled"]}
        elif content_type == "modpack":
            pack = instances.get_instance(instance_id).get("modpack") or {}
            if pack.get("project_id") == project["id"]:
                record = modpack.load_record(instance_id) or {}
                installed = {"version_id": record.get("version_id"), "version_number": pack.get("version")}
        return {
            "project": project,
            "members": [{"username": m["user"]["username"], "avatar_url": m["user"].get("avatar_url"),
                         "role": m.get("role")} for m in members],
            "organization": {"name": organization["name"], "icon_url": organization.get("icon_url")}
                            if organization else None,
            "installed": installed,
            "supported": content_type in content.TYPES or content_type == "modpack",
        }

    @api_call
    def project_versions(self, project_id, instance_id):
        """Every version of a project, marked with whether it fits this instance."""
        info = instances.get_instance(instance_id)
        loaders = set(modrinth.loaders_for(info["loader"]))
        result = []
        for v in modrinth.all_versions(project_id):
            file = modrinth.primary_file(v) or {}
            fits_loader = info["loader"] == "vanilla" or bool(loaders & set(v.get("loaders", []))) \
                or not set(v.get("loaders", [])) & {"fabric", "quilt", "forge", "neoforge"}
            result.append({
                "id": v["id"], "name": v.get("name"), "version_number": v.get("version_number"),
                "version_type": v.get("version_type"), "game_versions": v.get("game_versions", []),
                "loaders": v.get("loaders", []), "date_published": v.get("date_published"),
                "downloads": v.get("downloads", 0), "file_name": file.get("filename"), "size": file.get("size"),
                "fits": info["mc_version"] in v.get("game_versions", []) and fits_loader,
            })
        return result

    @api_call
    def version_changelogs(self, version_ids):
        return {v["id"]: v.get("changelog") or "" for v in modrinth.get_versions(version_ids)}

    @api_call
    def install_version(self, instance_id, project_id, version_id, title):
        """Install (or switch to) one exact version, in the background."""
        content_type = modrinth.get_project(project_id).get("project_type")
        if content_type == "modpack":
            version = modrinth.get_version(version_id)
            job = lambda report: modpack.install_from_modrinth(instance_id, project_id, report, version)
        elif content_type in content.TYPES:
            job = lambda report: updates.install_version(instance_id, content_type, version_id, report)
        else:
            raise ValueError(f"TuffLauncher can't install {content_type}s yet")
        return self._tasks.start(f"Installing {title}", job)

    @api_call
    def open_url(self, url):
        """Open a link in your normal web browser, never inside TuffLauncher."""
        if not str(url).startswith(("https://", "http://")):
            raise ValueError("Only web links can be opened")
        webbrowser.open(url)

    # ---------- updates ----------

    @api_call
    def check_updates(self, instance_id):
        """Installed files that have a newer version on Modrinth."""
        return updates.check(instance_id)

    @api_call
    def update_all(self, instance_id):
        name = instances.get_instance(instance_id)["name"]
        return self._tasks.start(f"Updating {name}", lambda report: updates.update_all(instance_id, report))

    @api_call
    def plan_version_change(self, instance_id, mc_version):
        """A preview of moving to another Minecraft version (nothing changes yet)."""
        return updates.plan_version_change(instance_id, mc_version)

    @api_call
    def change_version(self, instance_id, mc_version):
        name = instances.get_instance(instance_id)["name"]
        return self._tasks.start(f"Moving {name} to {mc_version}",
                                 lambda report: updates.change_version(instance_id, mc_version, report))

    @api_call
    def search_any_mods(self, query, offset=0):
        """Search every mod on Modrinth (for building presets)."""
        return modrinth.search(query, "mod", offset=offset)

    # ---------- default Minecraft settings and configs ----------

    @api_call
    def get_defaults(self):
        return defaults.status()

    @api_call
    def save_defaults(self, instance_id, options, config):
        return defaults.save_from_instance(instance_id, bool(options), bool(config))

    @api_call
    def clear_defaults(self, kind):
        return defaults.clear(kind)

    @api_call
    def apply_defaults(self, instance_id, options, config):
        defaults.apply_to_instance(instance_id, options=bool(options), config=bool(config))

    @api_call
    def get_default_options(self):
        return list(defaults.read_options().items())

    @api_call
    def save_default_options(self, pairs):
        defaults.write_options(dict(pairs))

    @api_call
    def open_defaults_folder(self):
        instances.open_in_file_manager(defaults.folder())

    @api_call
    def set_setting(self, key, value):
        settings.set_value(key, value)

    # ---------- mod presets ----------

    @api_call
    def list_presets(self):
        return presets.list_presets()

    @api_call
    def create_preset(self, name):
        return presets.create(name)

    @api_call
    def create_preset_from_instance(self, instance_id, name):
        return presets.create_from_instance(instance_id, name)

    @api_call
    def rename_preset(self, preset_id, name):
        return presets.rename(preset_id, name)

    @api_call
    def delete_preset(self, preset_id):
        presets.delete(preset_id)

    @api_call
    def add_preset_mod(self, preset_id, mod):
        return presets.add_mod(preset_id, mod)

    @api_call
    def remove_preset_mod(self, preset_id, project_id):
        return presets.remove_mod(preset_id, project_id)

    @api_call
    def apply_presets(self, instance_id, preset_ids):
        """Add presets to an existing instance, in the background."""
        name = instances.get_instance(instance_id)["name"]
        return self._tasks.start(f"Adding presets to {name}",
                                 lambda report: presets.install(instance_id, preset_ids, report))

    # ---------- playing ----------

    @api_call
    def play(self, instance_id):
        return self._start_launch(instance_id)

    @api_call
    def play_home_item(self, item_id):
        item = next((i for i in settings.load()["home"] if i.get("id") == item_id), None)
        if item is None:
            raise ValueError("That item no longer exists")
        if item["type"] == "server":
            return self._start_launch(item["instance"], server=item["address"])
        if item["type"] == "world":
            return self._start_launch(item["instance"], world=item["world"])
        return self._start_launch(item["instance"])

    def _start_launch(self, instance_id, server=None, world=None):
        name = instances.get_instance(instance_id)["name"]
        return self._tasks.start(f"Starting {name}", self._launch_job, instance_id, server, world)

    @staticmethod
    def _launch_job(report, instance_id, server, world):
        """Make sure the launcher is ready, then hand the launch over to it."""
        if settings.backend() == "modrinth":
            if not modrinth_app.is_installed():
                modrinth_app.install(on_progress=lambda f: report("Downloading the Modrinth App…", f))
            report("Starting the Modrinth App…", 1)
            modrinth_app.launch(instance_id, server=server, world=world)
            return {"instance": instance_id}
        report("Getting Prism Launcher ready…")
        prism.ensure_ready(on_progress=lambda f: report("Downloading Prism Launcher…", f))
        report("Starting Prism…", 1)
        prism.launch(instance_id, server=server, world=world)
        return {"instance": instance_id}

    @api_call
    def sign_in(self):
        return self._tasks.start("Signing in", self._sign_in_job)

    @staticmethod
    def _sign_in_job(report):
        if settings.backend() == "modrinth":
            if not modrinth_app.is_installed():
                modrinth_app.install(on_progress=lambda f: report("Downloading the Modrinth App…", f))
            report("Opening the Modrinth App. Sign in there…", 1)
            modrinth_app.open_window()
            return
        prism.ensure_ready(on_progress=lambda f: report("Downloading Prism Launcher…", f))
        report("Opening Prism's sign-in window…", 1)
        prism.open_window()

    @api_call
    def reinstall_prism(self):
        return self._tasks.start("Reinstalling Prism", lambda report: prism.install(
            on_progress=lambda f: report("Downloading Prism Launcher…", f)))

    # ---------- settings ----------

    @api_call
    def save_theme(self, theme):
        return settings.set_theme(theme)

    @api_call
    def reset_theme(self):
        return settings.reset_theme()

    @api_call
    def get_home(self):
        """Home items with what the page needs to draw them (names, icons)."""
        by_id = {i["id"]: i for i in instances.list_instances()}
        items = []
        for item in settings.load()["home"]:
            instance = by_id.get(item.get("instance"))
            entry = {**item, "instance_name": instance["name"] if instance else None,
                     "instance_icon": instance["icon"] if instance else None,
                     "missing": instance is None}
            if item["type"] == "world" and instance:
                entry["world_icon"] = instances.world_icon(item["instance"], item["world"])
            items.append(entry)
        return items

    @api_call
    def add_home_item(self, item):
        return settings.add_home_item(item)

    @api_call
    def remove_home_item(self, item_id):
        settings.remove_home_item(item_id)

    @api_call
    def move_home_item(self, item_id, direction):
        settings.move_home_item(item_id, direction)


def main():
    api = Api()
    theme = settings.load()["theme"]
    window = webview.create_window(
        "TuffLauncher",
        url=str(paths.ui_dir() / "index.html"),
        js_api=api,
        width=1240, height=780, min_size=(920, 580),
        background_color=theme["background"],
    )
    api._attach(window)
    # TUFF_DEBUG=1 python main.py opens the web inspector (right-click > Inspect).
    # On Linux the packaged app ships Qt's web view (GTK's can't be bundled),
    # so ask for it by name. Mac and Windows use the system's web view.
    gui = "qt" if sys.platform.startswith("linux") else None
    webview.start(gui=gui, debug=bool(os.environ.get("TUFF_DEBUG")))


if __name__ == "__main__":
    main()
