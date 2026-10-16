import bpy
import os
import traceback
import json
import fnmatch
import time

_is_loading_config = False

# --- PERFORMANCE CACHES ---
_script_cache = {}          # {filepath: (mtime, compiled_code)}
_items_cache = {}           # {dirpath: (timestamp, (files, dirs))}
_history_cache = None       # In-memory dict of execution history
_history_dirty = False      # Flag for delayed saving
_session_history = set()    # {local_rule_id} for once-per-session tracking

# ------------------------------------------------------------------------
#    Path Resolution Helpers
# ------------------------------------------------------------------------

def get_scripts_dir(config=None):
    """
    Resolves the absolute path to the scripts directory using Blender 5.3+ Project API.
    Returns empty string if no active project.
    """
    if hasattr(bpy.data, "project") and bpy.data.project:
        root = bpy.data.project.root_path
        if root:
            if config is None:
                prefs = bpy.context.preferences.addons.get(__package__)
                if prefs and hasattr(prefs, 'preferences'):
                    config = prefs.preferences.project_config
            
            rel_path = getattr(config, "scripts_path", "scripts")
            
            # Strip leading slashes so os.path.join treats it as relative
            if rel_path.startswith(('/', '\\')) and not os.path.isabs(rel_path):
                rel_path = rel_path.lstrip('/\\')
                
            return os.path.normpath(os.path.join(bpy.path.abspath(root), rel_path))
    return ""

def get_cached_items(scripts_dir):
    """Throttles recursive directory walks and returns a tuple of (files, directories)."""
    if not scripts_dir:
        return ([], ['.'])

    current_time = time.time()
    if scripts_dir in _items_cache:
        cache_time, items = _items_cache[scripts_dir]
        if current_time - cache_time < 2.0:  # 2-second cache
            return items
            
    files = []
    dirs = ['.'] # Include root as a selectable target
    
    try:
        if not os.path.exists(scripts_dir):
            os.makedirs(scripts_dir, exist_ok=True)

        for root, dirnames, filenames in os.walk(scripts_dir):
            # Exclude hidden directories and __pycache__ to optimize traversal speed
            dirnames[:] = [d for d in dirnames if not d.startswith('.') and d != '__pycache__']
            
            rel_root = os.path.relpath(root, scripts_dir)
            if rel_root != '.':
                dirs.append(rel_root.replace('\\', '/'))

            for filename in filenames:
                if filename.endswith('.py'):
                    if rel_root == '.':
                        files.append(filename)
                    else:
                        files.append(os.path.join(rel_root, filename).replace('\\', '/'))
    except (PermissionError, OSError):
        pass
        
    items = (files, dirs)
    _items_cache[scripts_dir] = (current_time, items)
    return items

# ------------------------------------------------------------------------
#    Rule Validation / Path Matching Logic
# ------------------------------------------------------------------------

def check_rule_conditions(config, filepath, file_filter, file_exclude, scope_include, scope_exclude, blender_versions="", precalc_paths=None):
    """Evaluates if a given blend file matches the flat rule scoping criteria."""
    
    # 0. Blender Version Check
    if blender_versions:
        current_version = bpy.app.version
        
        matched_version = False
        for target in (v.strip() for v in blender_versions.split(',')):
            if not target: continue
            
            modifier = None
            if target.endswith('+'):
                modifier = '+'
                target = target[:-1]
            elif target.endswith('-'):
                modifier = '-'
                target = target[:-1]
                
            target_parts = tuple(int(p.strip()) for p in target.split('.') if p.strip().isdigit())
            if not target_parts:
                continue
                
            compare_version = current_version[:len(target_parts)]
            
            if modifier == '+':
                if current_version >= target_parts:
                    matched_version = True
                    break
            elif modifier == '-':
                if compare_version <= target_parts:
                    matched_version = True
                    break
            else:
                if compare_version == target_parts:
                    matched_version = True
                    break
                    
        if not matched_version:
            return False

    # Unpack precalculated paths to save CPU cycles inside loops
    if precalc_paths:
        filename, filepath_norm, project_root_norm = precalc_paths
    else:
        filename = os.path.basename(filepath) if filepath else ""
        filepath_norm = os.path.normcase(os.path.abspath(filepath)).replace('\\', '/') if filepath else ""
        project_root_norm = ""
        if hasattr(bpy.data, "project") and bpy.data.project and bpy.data.project.root_path:
            project_root_norm = os.path.normcase(os.path.abspath(bpy.path.abspath(bpy.data.project.root_path))).replace('\\', '/')
            if not project_root_norm.endswith('/'):
                project_root_norm += '/'

    def format_file_pattern(p):
        p = p.strip()
        if not p: return ""
        if not any(char in p for char in ['*', '?', '[']):
            return f"*{p}*"
        return p

    # 1. Filename Filters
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
            
    # 2. Directory Scopes
    def match_scope_pattern(p):
        p = p.strip()
        if not p: return False
        
        has_wildcard = any(char in p for char in ['*', '?', '['])
        p_norm = os.path.normcase(p).replace('\\', '/')
        
        if project_root_norm and not p_norm.startswith('*'):
            p_norm = project_root_norm + p_norm.lstrip('/')
        elif not has_wildcard and not project_root_norm:
            p_norm = f"*{p_norm}*"
                
        if not has_wildcard:
            if not p_norm.endswith('/'):
                p_norm += '/*'
            else:
                p_norm += '*'
                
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
        return f"{rule.get('script_file')}:{rule.get('handler_type')}:{rule.get('file_filter', '')}:{rule.get('file_exclude', '')}:{rule.get('dir_scope_include', '')}:{rule.get('dir_scope_exclude', '')}:{rule.get('blender_versions', '')}"
    return f"{rule.script_file}:{rule.handler_type}:{rule.file_filter}:{rule.file_exclude}:{rule.dir_scope_include}:{rule.dir_scope_exclude}:{rule.blender_versions}"

# ------------------------------------------------------------------------
#    JSON Configuration Handlers
# ------------------------------------------------------------------------

def get_config_path(config=None):
    """
    Returns the absolute path to automaton.json using the Project API.
    """
    if hasattr(bpy.data, "project") and bpy.data.project:
        root = bpy.data.project.root_path
        if root:
            blender_proj_dir = os.path.normpath(os.path.join(bpy.path.abspath(root), ".blender_project"))
            if not os.path.exists(blender_proj_dir):
                try:
                    os.makedirs(blender_proj_dir, exist_ok=True)
                except OSError:
                    return None
            return os.path.join(blender_proj_dir, 'automaton.json')
    return None

def save_config(context, config):
    config_path = get_config_path(config)
    if not config_path: 
        return
        
    data = {"scripts_path": getattr(config, "scripts_path", "scripts"), "rules": []}
    for rule in config.rules:
        data["rules"].append({
            "script_file": rule.script_file,
            "handler_type": rule.handler_type,
            "blender_versions": rule.blender_versions,
            "file_filter": rule.file_filter,
            "file_exclude": rule.file_exclude,
            "dir_scope_include": rule.dir_scope_include,
            "dir_scope_exclude": rule.dir_scope_exclude,
            "cooldown_hours": rule.cooldown_hours,
            "once_per_session": rule.once_per_session,
            "enabled": rule.enabled
        })
        
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)
    except (OSError, TypeError, ValueError) as e:
        print(f"Automaton: Error saving config: {e}")

def load_config(context, config):
    global _is_loading_config
    config_path = get_config_path(config)
    
    _is_loading_config = True
    config.rules.clear()
    
    if config_path and os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            if isinstance(data, dict):
                if "scripts_path" in data:
                    config.scripts_path = data.get("scripts_path", "scripts")
                
            rules_data = data if isinstance(data, list) else data.get("rules", [])
            
            for item in rules_data:
                rule = config.rules.add()
                for key in ["script_file", "handler_type", "blender_versions", "file_filter", "file_exclude", "dir_scope_include", "dir_scope_exclude"]:
                    setattr(rule, key, item.get(key, getattr(rule, key)))
                rule.cooldown_hours = item.get("cooldown_hours", 0.0)
                rule.once_per_session = item.get("once_per_session", False)
                rule.enabled = item.get("enabled", True)
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f"Automaton: Error loading config: {e}")
            
    _is_loading_config = False

# ------------------------------------------------------------------------
#    Local History (Cooldown Tracking)
# ------------------------------------------------------------------------

def get_history_file_path():
    data_dir = bpy.utils.user_resource('DATAFILES', path="automaton", create=True)
    return os.path.join(data_dir, "automaton_history.json")

def load_history():
    global _history_cache
    if _history_cache is not None:
        return _history_cache
        
    path = get_history_file_path()
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                _history_cache = json.load(f)
                return _history_cache
        except (json.JSONDecodeError, OSError): 
            pass
        
    _history_cache = {}
    return _history_cache

def schedule_history_save():
    global _history_dirty
    _history_dirty = True

def _timer_save_history():
    """Background timer to flush memory history to disk without blocking handlers."""
    global _history_dirty
    if _history_dirty and _history_cache is not None:
        path = get_history_file_path()
        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(_history_cache, f)
            _history_dirty = False
        except (OSError, TypeError, ValueError) as e:
            print(f"Automaton Error: Failed to save history: {e}")
    return 5.0 # Check every 5 seconds

# ------------------------------------------------------------------------
#    App Handlers logic
# ------------------------------------------------------------------------

def get_compiled_script(filepath):
    """Compiles the python script once and caches it in memory until the file is modified."""
    try:
        mtime = os.path.getmtime(filepath)
    except OSError:
        return None
        
    if filepath in _script_cache:
        cached_mtime, code_obj = _script_cache[filepath]
        if cached_mtime == mtime:
            return code_obj
            
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            code_obj = compile(f.read(), filepath, 'exec')
            _script_cache[filepath] = (mtime, code_obj)
            return code_obj
    except (OSError, SyntaxError, ValueError) as e:
        print(f"Automaton Compile Error ({filepath}): {e}")
        return None

def execute_rules(config, scripts_dir, handler_name, rules_list, *args, **kwargs):
    scene = bpy.context.scene
    disabled_local_ids = []
    if scene and hasattr(scene, "automaton_disabled_rules"):
        disabled_local_ids = [d.rule_id for d in scene.automaton_disabled_rules]
        
    current_file = bpy.data.filepath
    
    # Pre-calculate expensive string normalizations ONCE per frame/handler execution
    filename = os.path.basename(current_file) if current_file else ""
    filepath_norm = os.path.normcase(os.path.abspath(current_file)).replace('\\', '/') if current_file else ""
    project_root_norm = ""
    
    if hasattr(bpy.data, "project") and bpy.data.project and bpy.data.project.root_path:
        project_root_norm = os.path.normcase(os.path.abspath(bpy.path.abspath(bpy.data.project.root_path))).replace('\\', '/')
        if not project_root_norm.endswith('/'):
            project_root_norm += '/'
            
    precalc_paths = (filename, filepath_norm, project_root_norm)

    history = None
    current_time = time.time()

    for rule in rules_list:
        is_dict = isinstance(rule, dict)
        r_enabled = rule.get('enabled', True) if is_dict else rule.enabled
        r_handler = rule.get('handler_type') if is_dict else rule.handler_type
        
        if not r_enabled or r_handler != handler_name:
            continue
            
        r_script = rule.get('script_file') if is_dict else rule.script_file
        if not r_script or r_script == 'NONE':
            continue
            
        r_versions = rule.get('blender_versions', "") if is_dict else rule.blender_versions
        r_filter = rule.get('file_filter', "") if is_dict else rule.file_filter
        r_exclude = rule.get('file_exclude', "") if is_dict else rule.file_exclude
        r_scope_in = rule.get('dir_scope_include', "") if is_dict else rule.dir_scope_include
        r_scope_ex = rule.get('dir_scope_exclude', "") if is_dict else rule.dir_scope_exclude
        
        # Check Scopes using pre-calculated paths
        if not check_rule_conditions(
            config, current_file, r_filter, r_exclude, r_scope_in, r_scope_ex, r_versions, precalc_paths
        ):
            continue
        
        local_rule_id = get_rule_id(rule)
        if local_rule_id in disabled_local_ids:
            continue

        r_once_per_session = rule.get('once_per_session', False) if is_dict else rule.once_per_session
        if r_once_per_session and local_rule_id in _session_history:
            continue

        r_cooldown = rule.get('cooldown_hours', 0.0) if is_dict else rule.cooldown_hours
        if r_cooldown > 0.0:
            if history is None: history = load_history()
            last_run = history.get(local_rule_id, 0.0)
            if (current_time - last_run) < (r_cooldown * 3600.0):
                continue

        filepath = os.path.normpath(os.path.join(scripts_dir, r_script))
        
        scripts_to_run = []
        if os.path.isdir(filepath):
            try:
                # Recursive execution: all .py files in the selected directory and subdirectories
                for root, dirnames, filenames in os.walk(filepath):
                    dirnames[:] = [d for d in dirnames if not d.startswith('.') and d != '__pycache__']
                    for f in filenames:
                        if f.endswith('.py'):
                            scripts_to_run.append(os.path.join(root, f))
                
                # Sort to guarantee deterministic execution order across multiple folders
                scripts_to_run.sort()
            except OSError:
                continue
        elif os.path.isfile(filepath):
            scripts_to_run.append(filepath)

        if not scripts_to_run:
            continue

        ran_at_least_one = False
        for sp in scripts_to_run:
            code_obj = get_compiled_script(sp)
            if code_obj:
                try:
                    script_globals = {
                        "__builtins__": __builtins__,
                        "bpy": bpy,
                        "AUTOMATON_TRIGGER": handler_name,
                        "AUTOMATON_SCOPE": r_scope_in,
                        "AUTOMATON_ARGS": args,
                        "AUTOMATON_KWARGS": kwargs
                    }
                    exec(code_obj, script_globals)
                    ran_at_least_one = True
                except Exception as e:
                    # Generic Exception kept exclusively here as arbitrary user-defined code is being executed via exec()
                    print(f"Automaton Error [{handler_name}]: Failed to run {os.path.basename(sp)}")
                    traceback.print_exc()
                    
        if ran_at_least_one:
            if r_once_per_session:
                _session_history.add(local_rule_id)
            if r_cooldown > 0.0:
                if history is None: history = load_history()
                history[local_rule_id] = current_time
                schedule_history_save()

def run_automated_scripts(handler_name, addon_id="automaton", *args, **kwargs):
    addon_prefs = bpy.context.preferences.addons.get(addon_id)
    if not addon_prefs: return
    
    # We only have one configuration per project now
    config = addon_prefs.preferences.project_config
    scripts_dir = get_scripts_dir(config)
    if scripts_dir and os.path.isdir(scripts_dir) and config.rules:
        execute_rules(config, scripts_dir, handler_name, config.rules, *args, **kwargs)

def register_core_timers():
    if not bpy.app.timers.is_registered(_timer_save_history):
        bpy.app.timers.register(_timer_save_history, first_interval=5.0)

def unregister_core_timers():
    if bpy.app.timers.is_registered(_timer_save_history):
        bpy.app.timers.unregister(_timer_save_history)
        _timer_save_history() # Force one last save on exit