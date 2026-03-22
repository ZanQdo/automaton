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
    """Resolves the absolute path to the scripts directory based on project root and relative path."""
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
#    Rule Validation / Path Matching Logic
# ------------------------------------------------------------------------

def check_rule_conditions(folder, filepath, file_filter, file_exclude, scope_include, scope_exclude):
    """Evaluates if a given blend file matches the flat rule scoping criteria anchored to a specific Project Root."""
    filename = os.path.basename(filepath) if filepath else ""
    
    def format_file_pattern(p):
        p = p.strip()
        if not p: return ""
        # Auto-wildcard for non-technical users
        if not any(char in p for char in ['*', '?', '[']):
            return f"*{p}*"
        return p

    # 1. Filename Filters (Quick short-circuits)
    if file_exclude and filename:
        patterns = [format_file_pattern(p) for p in file_exclude.split(',')]
        if any(fnmatch.fnmatch(filename, p) for p in patterns if p):
            return False
            
    if file_filter:
        if not filename: 
            return False
        patterns = [format_file_pattern(p) for p in file_filter.split(',')]
        if not any(fnmatch.fnmatch(filename, p) for p in patterns if p):
            return False
            
    # 2. Directory Scopes (Inbox-style filtering)
    if not filepath:
        filepath_norm = ""
    else:
        filepath_norm = os.path.normcase(os.path.abspath(filepath)).replace('\\', '/')
        
    project_root_norm = ""
    if folder and folder.project_root:
        project_root_norm = os.path.normcase(os.path.abspath(bpy.path.abspath(folder.project_root))).replace('\\', '/')
        if not project_root_norm.endswith('/'):
            project_root_norm += '/'

    def match_scope_pattern(p):
        p = p.strip()
        if not p: return False
        
        has_wildcard = any(char in p for char in ['*', '?', '['])
        p_norm = os.path.normcase(p).replace('\\', '/')
        
        # Translate // relative pseudo-root into strict project root match
        if p_norm.startswith('//'):
            if project_root_norm:
                p_norm = project_root_norm + p_norm[2:]
            else:
                p_norm = '*' + p_norm[1:]
                
            # Auto-wildcard logic for paths starting with // (e.g., //assets becomes //assets/*)
            if not has_wildcard:
                if not p_norm.endswith('/'):
                    p_norm += '/*'
                else:
                    p_norm += '*'
        else:
            # Auto-wildcard for standard word matches (e.g. chars becomes *chars*)
            if not has_wildcard:
                p_norm = f"*{p_norm}*"
                
        return fnmatch.fnmatch(filepath_norm, p_norm) or fnmatch.fnmatch(filepath_norm, '*' + p_norm)

    if scope_exclude and filepath_norm:
        patterns = [p.strip() for p in scope_exclude.split(',')]
        for p in patterns:
            if match_scope_pattern(p):
                return False
                
    if scope_include:
        if not filepath_norm: 
            return False
        matched = False
        patterns = [p.strip() for p in scope_include.split(',')]
        for p in patterns:
            if match_scope_pattern(p):
                matched = True
                break
        if not matched:
            return False
            
    return True

def get_rule_id(rule):
    """Generates a unique ID for a rule to track local overrides."""
    if isinstance(rule, dict):
        return f"{rule.get('script_file')}:{rule.get('handler_type')}:{rule.get('file_filter', '')}:{rule.get('file_exclude', '')}:{rule.get('dir_scope_include', '')}:{rule.get('dir_scope_exclude', '')}"
    return f"{rule.script_file}:{rule.handler_type}:{rule.file_filter}:{rule.file_exclude}:{rule.dir_scope_include}:{rule.dir_scope_exclude}"

# ------------------------------------------------------------------------
#    JSON Configuration Handlers
# ------------------------------------------------------------------------

def get_config_path(folder):
    scripts_dir = get_scripts_dir(folder)
    if not scripts_dir or not os.path.isdir(scripts_dir):
        return None
    return os.path.join(scripts_dir, 'automaton_config.json')

def save_config(context, folder):
    config_path = get_config_path(folder)
    if not config_path: 
        return
        
    data = {
        "name": folder.name,
        "rules": []
    }
    for rule in folder.rules:
        data["rules"].append({
            "script_file": rule.script_file,
            "handler_type": rule.handler_type,
            "file_filter": rule.file_filter,
            "file_exclude": rule.file_exclude,
            "dir_scope_include": rule.dir_scope_include,
            "dir_scope_exclude": rule.dir_scope_exclude,
            "cooldown_hours": getattr(rule, "cooldown_hours", 0.0),
            "enabled": rule.enabled
        })
        
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"Automaton: Error saving config: {e}")

def load_config(context, folder):
    global _is_loading_config
    config_path = get_config_path(folder)
    
    _is_loading_config = True
    folder.rules.clear()
    
    if config_path and os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            if isinstance(data, dict) and "name" in data:
                folder.name = data.get("name", "New Project")
                
            rules_data = data if isinstance(data, list) else data.get("rules", [])
            
            for item in rules_data:
                rule = folder.rules.add()
                rule.script_file = item.get("script_file", "NONE")
                rule.handler_type = item.get("handler_type", "load_post")
                rule.file_filter = item.get("file_filter", "")
                rule.file_exclude = item.get("file_exclude", "")
                rule.dir_scope_include = item.get("dir_scope_include", "")
                rule.dir_scope_exclude = item.get("dir_scope_exclude", "")
                rule.cooldown_hours = item.get("cooldown_hours", 0.0)
                rule.enabled = item.get("enabled", True)
        except Exception as e:
            print(f"Automaton: Error loading config: {e}")
            
    _is_loading_config = False

# ------------------------------------------------------------------------
#    Local History (Cooldown Tracking)
# ------------------------------------------------------------------------

def get_history_file_path():
    data_dir = bpy.utils.user_resource('DATAFILES', path="automaton", create=True)
    return os.path.join(data_dir, "automaton_history.json")

def load_history():
    path = get_history_file_path()
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except: pass
    return {}

def save_history(data):
    path = get_history_file_path()
    try:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f)
    except Exception as e:
        print(f"Automaton Error: Failed to save execution history: {e}")

# ------------------------------------------------------------------------
#    App Handlers logic
# ------------------------------------------------------------------------

def execute_rules(folder, scripts_dir, handler_name, rules_list, *args, **kwargs):
    scene = bpy.context.scene
    disabled_local_ids = []
    if scene and hasattr(scene, "automaton_disabled_rules"):
        disabled_local_ids = [d.rule_id for d in scene.automaton_disabled_rules]
        
    current_file = bpy.data.filepath

    history = None
    history_modified = False
    current_time = time.time()

    for rule in rules_list:
        # Handle both dicts (legacy/fallback) and PropertyGroups
        is_dict = isinstance(rule, dict)
        r_enabled = rule.get('enabled', True) if is_dict else getattr(rule, 'enabled', True)
        r_handler = rule.get('handler_type') if is_dict else getattr(rule, 'handler_type', None)
        
        if not r_enabled or r_handler != handler_name:
            continue
            
        r_script = rule.get('script_file') if is_dict else getattr(rule, 'script_file', None)
        if not r_script or r_script == 'NONE':
            continue
            
        r_filter = rule.get('file_filter', "") if is_dict else getattr(rule, 'file_filter', "")
        r_exclude = rule.get('file_exclude', "") if is_dict else getattr(rule, 'file_exclude', "")
        r_scope_in = rule.get('dir_scope_include', "") if is_dict else getattr(rule, 'dir_scope_include', "")
        r_scope_ex = rule.get('dir_scope_exclude', "") if is_dict else getattr(rule, 'dir_scope_exclude', "")
        
        # Check Scopes and Filters using the Project Root anchoring
        if not check_rule_conditions(
            folder,
            current_file, 
            r_filter, 
            r_exclude, 
            r_scope_in, 
            r_scope_ex
        ):
            continue
        
        # Check local overrides (UI Toggles)
        local_rule_id = get_rule_id(rule)
        if local_rule_id in disabled_local_ids:
            continue

        # Check Cooldown logic
        r_cooldown = rule.get('cooldown_hours', 0.0) if is_dict else getattr(rule, 'cooldown_hours', 0.0)
        if r_cooldown > 0.0:
            if history is None: history = load_history()
            last_run = history.get(local_rule_id, 0.0)
            if (current_time - last_run) < (r_cooldown * 3600.0):
                continue

        filepath = os.path.join(scripts_dir, r_script)
        if os.path.exists(filepath):
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    script_globals = globals().copy()
                    script_globals["AUTOMATON_TRIGGER"] = handler_name
                    script_globals["AUTOMATON_SCOPE"] = r_scope_in
                    script_globals["AUTOMATON_ARGS"] = args
                    script_globals["AUTOMATON_KWARGS"] = kwargs
                    exec(compile(f.read(), filepath, 'exec'), script_globals)
                    
                if r_cooldown > 0.0:
                    if history is None: history = load_history()
                    history[local_rule_id] = current_time
                    history_modified = True

            except Exception as e:
                print(f"Automaton Error [{handler_name}]: Failed to run {r_script}")
                traceback.print_exc()

    if history_modified and history is not None:
        save_history(history)

def run_automated_scripts(handler_name, addon_id="automaton", *args, **kwargs):
    addon_prefs = bpy.context.preferences.addons.get(addon_id)
    if not addon_prefs:
        return
        
    prefs = addon_prefs.preferences
    
    for folder in prefs.folders:
        scripts_dir = get_scripts_dir(folder)
        if not scripts_dir or not os.path.isdir(scripts_dir):
            continue
            
        # Direct iteration over Memory Properties instead of disk JSON per frame
        rules_to_run = folder.rules
        if rules_to_run:
            execute_rules(folder, scripts_dir, handler_name, rules_to_run, *args, **kwargs)