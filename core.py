import bpy
import os
import traceback
import json
import fnmatch
import time

_is_loading_config = False

# ------------------------------------------------------------------------
#    Path Resolution Helpers
# ------------------------------------------------------------------------

def get_scripts_dir(folder):
    """Resolves the absolute path to the scripts directory based on root and relative path."""
    if not folder.project_root:
        return ""
    root = bpy.path.abspath(folder.project_root)
    
    if not folder.scripts_rel_path:
        return os.path.normpath(root)
        
    raw_rel = folder.scripts_rel_path
    if raw_rel.startswith('//'):
        raw_rel = raw_rel[2:]
        
    rel_path = os.path.normpath(raw_rel)
    return os.path.normpath(os.path.join(root, rel_path))

def get_config_path(scripts_dir):
    """Returns the path to the shared config file within the scripts directory."""
    if not scripts_dir or not os.path.isdir(scripts_dir):
        return None
    return os.path.join(scripts_dir, 'automaton_config.json')

def get_kitsu_project_root(context):
    """Helper to safely find the Kitsu project root directory."""
    for key in context.preferences.addons.keys():
        if "blender_kitsu" in key:
            addon = context.preferences.addons.get(key)
            if addon and hasattr(addon, "preferences"):
                if hasattr(addon.preferences, "project_root_dir"):
                    return addon.preferences.project_root_dir
    return ""

# ------------------------------------------------------------------------
#    JSON Configuration Handlers
# ------------------------------------------------------------------------

def sync_folder_subpaths(folder):
    """Ensures subpath inherited rules dynamically match the parent project rules."""
    if not folder:
        return
        
    global _is_loading_config
    was_loading = _is_loading_config
    _is_loading_config = True  
    
    try:
        for sp in folder.subpaths:
            needs_sync = False
            if len(sp.inherited_rules) != len(folder.rules):
                needs_sync = True
            else:
                for r, inh in zip(folder.rules, sp.inherited_rules):
                    if (r.script_file != inh.script_file or 
                        r.handler_type != inh.handler_type or 
                        r.file_filter != inh.file_filter or 
                        r.file_exclude != inh.file_exclude or
                        r.cooldown_hours != inh.cooldown_hours or
                        getattr(r, "run_in_projects", False) != getattr(inh, "run_in_projects", False) or
                        getattr(r, "run_globally", False) != getattr(inh, "run_globally", False)):
                        needs_sync = True
                        break
                        
            if needs_sync:
                current_disabled = [f"{inh.script_file}:{inh.handler_type}:{inh.file_filter}:{inh.file_exclude}" for inh in sp.inherited_rules if not inh.enabled]
                current_disabled.extend([d.rule_id for d in sp.disabled_project_rules])
                
                sp.inherited_rules.clear()
                for rule in folder.rules:
                    inh = sp.inherited_rules.add()
                    inh.script_file = rule.script_file
                    inh.handler_type = rule.handler_type
                    inh.file_filter = rule.file_filter
                    inh.file_exclude = rule.file_exclude
                    inh.cooldown_hours = rule.cooldown_hours
                    inh.run_in_projects = getattr(rule, "run_in_projects", False)
                    inh.run_globally = getattr(rule, "run_globally", False)
                    
                    rule_id = f"{rule.script_file}:{rule.handler_type}:{rule.file_filter}:{rule.file_exclude}"
                    if rule_id in current_disabled:
                        inh.enabled = False
                    else:
                        inh.enabled = True
                        
                sp.disabled_project_rules.clear()
    finally:
        _is_loading_config = was_loading

def save_config_data(scripts_dir, rules, project_name="", subpaths=None):
    if not scripts_dir or not os.path.isdir(scripts_dir):
        return
        
    config_path = get_config_path(scripts_dir)
    if not config_path: 
        return
        
    data = {"name": project_name, "rules": [], "subpaths": []}
    is_global = not bool(project_name)
    
    for rule in rules:
        rule_data = {
            "script_file": rule.script_file,
            "handler_type": rule.handler_type,
            "file_filter": rule.file_filter,
            "file_exclude": rule.file_exclude,
            "cooldown_hours": getattr(rule, "cooldown_hours", 0.0),
            "enabled": rule.enabled
        }
        
        if is_global:
            rule_data["run_in_projects"] = getattr(rule, "run_in_projects", False)
        else:
            rule_data["run_globally"] = getattr(rule, "run_globally", False)
            
        data["rules"].append(rule_data)
        
    if subpaths:
        for sp in subpaths:
            sp_data = {"rel_path": sp.rel_path, "rules": [], "inherited_overrides": []}
            for rule in sp.rules:
                # Subpaths don't use run_in_projects or run_globally in the UI, so we omit both
                sp_data["rules"].append({
                    "script_file": rule.script_file,
                    "handler_type": rule.handler_type,
                    "file_filter": rule.file_filter,
                    "file_exclude": rule.file_exclude,
                    "cooldown_hours": getattr(rule, "cooldown_hours", 0.0),
                    "enabled": rule.enabled
                })
            for inh in sp.inherited_rules:
                if not inh.enabled:
                    sp_data["inherited_overrides"].append({
                        "script_file": inh.script_file,
                        "handler_type": inh.handler_type,
                        "file_filter": inh.file_filter,
                        "file_exclude": getattr(inh, "file_exclude", ""),
                        "enabled": False
                    })
            data["subpaths"].append(sp_data)
        
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"Automaton: Error saving config to {scripts_dir}: {e}")

def load_config_data(scripts_dir, rules_collection, folder_obj=None):
    global _is_loading_config
    config_path = get_config_path(scripts_dir)
    
    _is_loading_config = True
    rules_collection.clear()
    
    if config_path and os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            rules_data = data if isinstance(data, list) else data.get("rules", [])
            
            if folder_obj and isinstance(data, dict):
                if "name" in data:
                    folder_obj.name = data.get("name", "New Project")
                if "subpaths" in data:
                    folder_obj.subpaths.clear()
                    for sp_data in data["subpaths"]:
                        sp = folder_obj.subpaths.add()
                        sp.rel_path = sp_data.get("rel_path", "")
                        for rule_item in sp_data.get("rules", []):
                            r = sp.rules.add()
                            r.script_file = rule_item.get("script_file", "NONE")
                            r.handler_type = rule_item.get("handler_type", "load_post")
                            r.file_filter = rule_item.get("file_filter", "")
                            r.file_exclude = rule_item.get("file_exclude", "")
                            r.cooldown_hours = rule_item.get("cooldown_hours", 0.0)
                            r.run_in_projects = rule_item.get("run_in_projects", False)
                            r.run_globally = rule_item.get("run_globally", False)
                            r.enabled = rule_item.get("enabled", True)
                        sp.disabled_project_rules.clear()
                        for over_item in sp_data.get("inherited_overrides", []):
                            if not over_item.get("enabled", True):
                                d = sp.disabled_project_rules.add()
                                d.rule_id = f"{over_item.get('script_file')}:{over_item.get('handler_type')}:{over_item.get('file_filter', '')}:{over_item.get('file_exclude', '')}"
                            
            for item in rules_data:
                rule = rules_collection.add()
                rule.script_file = item.get("script_file", "NONE")
                rule.handler_type = item.get("handler_type", "load_post")
                rule.file_filter = item.get("file_filter", "")
                rule.file_exclude = item.get("file_exclude", "")
                rule.cooldown_hours = item.get("cooldown_hours", 0.0)
                rule.run_in_projects = item.get("run_in_projects", False)
                rule.run_globally = item.get("run_globally", False)
                rule.enabled = item.get("enabled", True)
        except Exception as e:
            print(f"Automaton: Error loading config from {scripts_dir}: {e}")
            
    if folder_obj:
        sync_folder_subpaths(folder_obj)
        
    _is_loading_config = False

def save_config(context, folder):
    sync_folder_subpaths(folder)
    save_config_data(get_scripts_dir(folder), folder.rules, folder.name, folder.subpaths)

def load_config(context, folder):
    load_config_data(get_scripts_dir(folder), folder.rules, folder_obj=folder)

def save_general_config(context, prefs):
    if prefs.general_scripts_path:
        save_config_data(bpy.path.abspath(prefs.general_scripts_path), prefs.general_rules)

def load_general_config(context, prefs):
    if prefs.general_scripts_path:
        load_config_data(bpy.path.abspath(prefs.general_scripts_path), prefs.general_rules)

# ------------------------------------------------------------------------
#    Local History (Cooldown Tracking)
# ------------------------------------------------------------------------

def get_history_file_path():
    """Returns the path to the local history file stored securely in Blender's user data."""
    data_dir = bpy.utils.user_resource('DATAFILES', path="automaton", create=True)
    return os.path.join(data_dir, "automaton_history.json")

def load_history():
    """Loads the execution history for checking cooldowns."""
    path = get_history_file_path()
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return {}

def save_history(data):
    """Saves the updated execution history."""
    path = get_history_file_path()
    try:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f)
    except Exception as e:
        print(f"Automaton Error: Failed to save execution history: {e}")

# ------------------------------------------------------------------------
#    App Handlers logic
# ------------------------------------------------------------------------

def execute_triggers(scripts_dir, handler_name, rules_list, project_name="", subpath=""):
    scene = bpy.context.scene
    disabled_local_ids = []
    if scene and hasattr(scene, "automaton_disabled_triggers"):
        disabled_local_ids = [d.trigger_id for d in scene.automaton_disabled_triggers]
        
    current_file = bpy.data.filepath
    current_filename = os.path.basename(current_file) if current_file else ""

    history = None
    history_modified = False
    current_time = time.time()

    for rule in rules_list:
        if rule.get('enabled', True) and rule.get('handler_type') == handler_name:
            script_name = rule.get('script_file')
            if not script_name or script_name == 'NONE':
                continue
            
            # Check Include Filters
            file_filter = rule.get('file_filter', "")
            if file_filter:
                if not current_filename:
                    continue
                patterns = [p.strip() for p in file_filter.split(',')]
                if not any(fnmatch.fnmatch(current_filename, p) for p in patterns if p):
                    continue
            
            # Check Exclude Filters
            file_exclude = rule.get('file_exclude', "")
            if file_exclude and current_filename:
                patterns = [p.strip() for p in file_exclude.split(',')]
                if any(fnmatch.fnmatch(current_filename, p) for p in patterns if p):
                    continue
            
            # Legacy id for local disable overrides (needs to match old signature)
            local_trigger_id = f"{script_name}:{handler_name}:{file_filter}:{file_exclude}"
            if local_trigger_id in disabled_local_ids:
                continue

            # Check Cooldown logic
            cooldown_hours = rule.get('cooldown_hours', 0.0)
            if cooldown_hours > 0.0:
                # Include project and subpath to keep triggers isolated by context
                trigger_subpath = rule.get('_source_subpath', subpath)
                global_trigger_id = f"{project_name}:{trigger_subpath}:{script_name}:{handler_name}:{file_filter}:{file_exclude}"
                if history is None:
                    history = load_history()
                
                last_run = history.get(global_trigger_id, 0.0)
                # If the elapsed time is less than the cooldown (converted to seconds), skip execution
                if (current_time - last_run) < (cooldown_hours * 3600.0):
                    continue

            filepath = os.path.join(scripts_dir, script_name)
            if os.path.exists(filepath):
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        script_globals = globals().copy()
                        script_globals["AUTOMATON_TRIGGER"] = handler_name
                        script_globals["AUTOMATON_PROJECT"] = project_name
                        script_globals["AUTOMATON_SUBPATH"] = subpath
                        exec(compile(f.read(), filepath, 'exec'), script_globals)
                        
                    # Upon successful execution, record it if a cooldown applies
                    if cooldown_hours > 0.0:
                        if history is None:
                            history = load_history()
                        history[global_trigger_id] = current_time
                        history_modified = True

                except Exception as e:
                    print(f"Automaton Error [{handler_name}]: Failed to run {script_name}")
                    traceback.print_exc()

    # Only save history file if we updated a timestamp
    if history_modified and history is not None:
        save_history(history)

def run_automated_scripts(handler_name, addon_id="automaton"):
    addon_prefs = bpy.context.preferences.addons.get(addon_id)
    if not addon_prefs:
        return
        
    prefs = addon_prefs.preferences
    matched_project = False
    abs_blend_path = ""
    
    if bpy.data.filepath:
        abs_blend_path = os.path.normcase(os.path.abspath(bpy.path.abspath(bpy.data.filepath)))
        
    for folder in prefs.folders:
        if not folder.project_root:
            continue
            
        is_current_project = False
        abs_project_root = os.path.normcase(os.path.abspath(bpy.path.abspath(folder.project_root)))
        if not abs_project_root.endswith(os.sep):
            abs_project_root += os.sep
            
        if abs_blend_path and abs_blend_path.startswith(abs_project_root):
            matched_project = True
            is_current_project = True
            
        scripts_dir = get_scripts_dir(folder)
        if scripts_dir:
            config_path = get_config_path(scripts_dir)
            if config_path and os.path.exists(config_path):
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                except: continue
                
                root_rules = data if isinstance(data, list) else data.get("rules", [])
                subpaths = [] if isinstance(data, list) else data.get("subpaths", [])
                
                best_sp_match_len = -1
                best_sp_data = None
                
                if is_current_project:
                    for sp in subpaths:
                        rel = sp.get("rel_path", "")
                        if not rel: continue
                        abs_sp = os.path.normcase(os.path.abspath(os.path.join(bpy.path.abspath(folder.project_root), rel)))
                        if not abs_sp.endswith(os.sep): abs_sp += os.sep
                        if abs_blend_path and abs_blend_path.startswith(abs_sp):
                            if len(abs_sp) > best_sp_match_len:
                                best_sp_match_len = len(abs_sp)
                                best_sp_data = sp
                            
                rules_to_run = []
                added_ids = set()
                disabled_ids = []
                
                if is_current_project:
                    if best_sp_data is not None:
                        disabled_items = best_sp_data.get("inherited_overrides", [])
                        disabled_ids = [f"{d.get('script_file')}:{d.get('handler_type')}:{d.get('file_filter', '')}:{d.get('file_exclude', '')}" for d in disabled_items if not d.get('enabled', True)]
                        
                        for r in root_rules:
                            r_id = f"{r.get('script_file')}:{r.get('handler_type')}:{r.get('file_filter', '')}:{r.get('file_exclude', '')}"
                            if r_id not in disabled_ids:
                                r["_source_subpath"] = ""
                                rules_to_run.append(r)
                                added_ids.add(r_id)
                        for r in best_sp_data.get("rules", []):
                            r_id = f"{r.get('script_file')}:{r.get('handler_type')}:{r.get('file_filter', '')}:{r.get('file_exclude', '')}"
                            if r_id not in added_ids:
                                r["_source_subpath"] = best_sp_data.get("rel_path", "")
                                rules_to_run.append(r)
                                added_ids.add(r_id)
                    else:
                        for r in root_rules:
                            r_id = f"{r.get('script_file')}:{r.get('handler_type')}:{r.get('file_filter', '')}:{r.get('file_exclude', '')}"
                            r["_source_subpath"] = ""
                            rules_to_run.append(r)
                            added_ids.add(r_id)

                # Add globally targeted project rules, respecting local subpath disablement
                for r in root_rules:
                    if r.get("run_globally", False):
                        r_id = f"{r.get('script_file')}:{r.get('handler_type')}:{r.get('file_filter', '')}:{r.get('file_exclude', '')}"
                        if r_id not in added_ids and r_id not in disabled_ids:
                            r["_source_subpath"] = ""
                            rules_to_run.append(r)
                            added_ids.add(r_id)
                for sp in subpaths:
                    sp_rel = sp.get("rel_path", "")
                    for r in sp.get("rules", []):
                        if r.get("run_globally", False):
                            r_id = f"{r.get('script_file')}:{r.get('handler_type')}:{r.get('file_filter', '')}:{r.get('file_exclude', '')}"
                            if r_id not in added_ids:
                                r["_source_subpath"] = sp_rel
                                rules_to_run.append(r)
                                added_ids.add(r_id)
                    
                if rules_to_run:
                    execute_triggers(
                        scripts_dir, 
                        handler_name, 
                        rules_to_run, 
                        project_name=folder.name, 
                        subpath=best_sp_data.get("rel_path", "") if best_sp_data else ""
                    )
            
    if prefs.general_scripts_path:
        scripts_dir = bpy.path.abspath(prefs.general_scripts_path)
        if scripts_dir:
            config_path = get_config_path(scripts_dir)
            if config_path and os.path.exists(config_path):
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    root_rules = data if isinstance(data, list) else data.get("rules", [])
                    
                    rules_to_run = []
                    for r in root_rules:
                        if matched_project and not r.get("run_in_projects", False):
                            continue
                        rules_to_run.append(r)
                        
                    if rules_to_run:
                        execute_triggers(scripts_dir, handler_name, rules_to_run, project_name="GLOBAL", subpath="")
                except: pass