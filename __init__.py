import bpy
import os
import traceback
import json
import fnmatch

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
        
    # Strip leading '//' if Blender's file browser inserted it
    raw_rel = folder.scripts_rel_path
    if raw_rel.startswith('//'):
        raw_rel = raw_rel[2:]
        
    # Ensure standard OS path separators are used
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
    _is_loading_config = True  # Prevent recursion with property update callbacks
    
    try:
        for sp in folder.subpaths:
            needs_sync = False
            # Check if lengths don't match
            if len(sp.inherited_rules) != len(folder.rules):
                needs_sync = True
            else:
                # Check if any individual properties don't match or order changed
                for r, inh in zip(folder.rules, sp.inherited_rules):
                    if (r.script_file != inh.script_file or 
                        r.handler_type != inh.handler_type or 
                        r.file_filter != inh.file_filter or 
                        r.file_exclude != inh.file_exclude):
                        needs_sync = True
                        break
                        
            if needs_sync:
                # Collect currently disabled rule IDs to preserve their state across syncs
                current_disabled = [f"{inh.script_file}:{inh.handler_type}:{inh.file_filter}:{inh.file_exclude}" for inh in sp.inherited_rules if not inh.enabled]
                current_disabled.extend([d.rule_id for d in sp.disabled_project_rules])
                
                sp.inherited_rules.clear()
                for rule in folder.rules:
                    inh = sp.inherited_rules.add()
                    inh.script_file = rule.script_file
                    inh.handler_type = rule.handler_type
                    inh.file_filter = rule.file_filter
                    inh.file_exclude = rule.file_exclude
                    
                    rule_id = f"{rule.script_file}:{rule.handler_type}:{rule.file_filter}:{rule.file_exclude}"
                    
                    # Apply preserved disabled states correctly
                    if rule_id in current_disabled:
                        inh.enabled = False
                    else:
                        inh.enabled = True
                        
                sp.disabled_project_rules.clear() # List no longer needed after sync
    finally:
        _is_loading_config = was_loading

def save_config_data(scripts_dir, rules, project_name="", subpaths=None):
    """Writes rules collection and project name into a JSON file in the specified directory."""
    if not scripts_dir or not os.path.isdir(scripts_dir):
        return
        
    config_path = get_config_path(scripts_dir)
    if not config_path: 
        return
        
    data = {
        "name": project_name,
        "rules": [],
        "subpaths": []
    }
    
    for rule in rules:
        data["rules"].append({
            "script_file": rule.script_file,
            "handler_type": rule.handler_type,
            "file_filter": rule.file_filter,
            "file_exclude": rule.file_exclude,
            "enabled": rule.enabled
        })
        
    if subpaths:
        for sp in subpaths:
            sp_data = {
                "rel_path": sp.rel_path,
                "rules": [],
                "inherited_overrides": []
            }
            # Save custom subpath rules
            for rule in sp.rules:
                sp_data["rules"].append({
                    "script_file": rule.script_file,
                    "handler_type": rule.handler_type,
                    "file_filter": rule.file_filter,
                    "file_exclude": rule.file_exclude,
                    "enabled": rule.enabled
                })
            # Save inherited rule overrides (only if disabled)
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
    """Reads JSON file from the directory and updates the rules collection and folder name."""
    global _is_loading_config
    config_path = get_config_path(scripts_dir)
    
    _is_loading_config = True
    rules_collection.clear()
    
    if config_path and os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            rules_data = data if isinstance(data, list) else data.get("rules", [])
            
            # Apply project name and subpaths if provided a folder object
            if folder_obj and isinstance(data, dict):
                if "name" in data:
                    folder_obj.name = data.get("name", "New Project")
                
                if "subpaths" in data:
                    folder_obj.subpaths.clear()
                    for sp_data in data["subpaths"]:
                        sp = folder_obj.subpaths.add()
                        sp.rel_path = sp_data.get("rel_path", "")
                        
                        # Load custom rules
                        for rule_item in sp_data.get("rules", []):
                            r = sp.rules.add()
                            r.script_file = rule_item.get("script_file", "NONE")
                            r.handler_type = rule_item.get("handler_type", "load_post")
                            r.file_filter = rule_item.get("file_filter", "")
                            r.file_exclude = rule_item.get("file_exclude", "")
                            r.enabled = rule_item.get("enabled", True)
                        
                        # Load inherited overrides
                        # We store them temporarily in 'disabled_project_rules' string format for the sync logic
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
#    Properties & Data
# ------------------------------------------------------------------------

def trigger_save(self, context):
    """Callback to trigger auto-saving when a user edits a property in the UI"""
    global _is_loading_config
    if _is_loading_config:
        return
        
    prefs = context.preferences.addons.get(__package__)
    if not prefs: 
        return
    prefs = prefs.preferences
    
    if hasattr(self, "rules") and hasattr(self, "project_root"):  # It is an AutomatonFolder
        save_config(context, self)
    elif hasattr(self, "rules") and hasattr(self, "rel_path"): # It is an AutomatonSubpath
        for folder in prefs.folders:
            for sp in folder.subpaths:
                if sp.as_pointer() == self.as_pointer():
                    save_config(context, folder)
                    return
    elif hasattr(self, "script_file") or hasattr(self, "is_inherited"):  # It is an AutomatonRule or InheritedRule
        # Check global rules
        for rule in prefs.general_rules:
            if rule.as_pointer() == self.as_pointer():
                save_general_config(context, prefs)
                return
        # Check project rules
        for folder in prefs.folders:
            for rule in folder.rules:
                if rule.as_pointer() == self.as_pointer():
                    save_config(context, folder)
                    return
            # Check subpath rules
            for sp in folder.subpaths:
                for rule in sp.rules:
                    if rule.as_pointer() == self.as_pointer():
                        save_config(context, folder)
                        return
                for rule in sp.inherited_rules:
                    if rule.as_pointer() == self.as_pointer():
                        save_config(context, folder)
                        return

def trigger_load(self, context):
    """Callback to load rules immediately when a path is changed"""
    global _is_loading_config
    if _is_loading_config:
        return
    if hasattr(self, "rules"): # Ensure self is an AutomatonFolder
        load_config(context, self)

def trigger_load_general(self, context):
    """Callback to load rules for the global configuration"""
    global _is_loading_config
    if _is_loading_config:
        return
    load_general_config(context, self)

def defer_panel_update():
    prefs = bpy.context.preferences.addons.get(__package__)
    if not prefs: return None
    prefs = prefs.preferences
    
    try: bpy.utils.unregister_class(AUTOMATON_PT_view3d_panel)
    except: pass
    try: bpy.utils.unregister_class(AUTOMATON_PT_vse_panel)
    except: pass
    
    AUTOMATON_PT_view3d_panel.bl_category = prefs.panel_tab_name
    AUTOMATON_PT_vse_panel.bl_category = prefs.panel_tab_name
    
    try: bpy.utils.register_class(AUTOMATON_PT_view3d_panel)
    except: pass
    try: bpy.utils.register_class(AUTOMATON_PT_vse_panel)
    except: pass
    
    return None

def update_panel_category(self, context):
    if not bpy.app.timers.is_registered(defer_panel_update):
        bpy.app.timers.register(defer_panel_update, first_interval=0.01)

def auto_detect_scripts_path(self, context):
    """Callback when project_root changes. Sets scripts path based on Kitsu match."""
    global _is_loading_config
    if _is_loading_config:
        return
        
    if self.project_root:
        kitsu_root = get_kitsu_project_root(context)
        is_kitsu = False
        
        if kitsu_root:
            try:
                abs_current = os.path.normcase(os.path.abspath(bpy.path.abspath(self.project_root)))
                abs_kitsu = os.path.normcase(os.path.abspath(bpy.path.abspath(kitsu_root)))
                is_kitsu = (abs_current == abs_kitsu)
            except Exception:
                pass
                
        if is_kitsu:
            self.scripts_rel_path = "svn/tools/automaton"
        else:
            self.scripts_rel_path = "automaton"
            
    trigger_load(self, context)

def get_available_scripts(self, context):
    """Callback to populate the EnumProperty with scripts from the resolved directory."""
    items = [("NONE", "None", "No script selected")]
    try:
        prefs = context.preferences.addons[__package__].preferences
        scripts_dir = None
        
        # 1. Check Global Rules
        for rule in prefs.general_rules:
            if rule.as_pointer() == self.as_pointer():
                if prefs.general_scripts_path:
                    scripts_dir = bpy.path.abspath(prefs.general_scripts_path)
                break
                
        # 2. Check Project Folders if not found
        if not scripts_dir:
            for folder in prefs.folders:
                for rule in folder.rules:
                    if rule.as_pointer() == self.as_pointer():
                        scripts_dir = get_scripts_dir(folder)
                        break
                if not scripts_dir:
                    for sp in folder.subpaths:
                        for rule in sp.rules:
                            if rule.as_pointer() == self.as_pointer():
                                scripts_dir = get_scripts_dir(folder)
                                break
                        if scripts_dir: break
                if scripts_dir:
                    break
                
        if scripts_dir and os.path.isdir(scripts_dir):
            py_files = [f for f in os.listdir(scripts_dir) if f.endswith('.py')]
            for f in sorted(py_files):
                items.append((f, os.path.splitext(f)[0], ""))
                
        return items
    except Exception:
        return items

class AutomatonRule(bpy.types.PropertyGroup):
    script_file: bpy.props.EnumProperty(
        name="Script",
        items=get_available_scripts,
        update=trigger_save
    )
    handler_type: bpy.props.EnumProperty(
        name="Event",
        items=[
            ('animation_playback_pre', "Before Animation Playback", "Run before starting animation playback"),
            ('animation_playback_post', "After Animation Playback", "Run after ending animation playback"),
            ('blend_import_pre', "Before Blend Import", "Run before linking or appending data"),
            ('blend_import_post', "After Blend Import", "Run after linking or appending data"),
            ('composite_pre', "Before Composite", "Run before compositing background job"),
            ('composite_post', "After Composite", "Run after compositing background job"),
            ('composite_cancel', "On Composite Cancel", "Run on canceling a compositing background job"),
            ('depsgraph_update_pre', "Before Depsgraph Update", "Run before scene data updates"),
            ('depsgraph_update_post', "After Depsgraph Update", "Run after scene data updates"),
            ('frame_change_pre', "Before Frame Change", "Run before frame change"),
            ('frame_change_post', "After Frame Change", "Run after frame change"),
            ('load_pre', "Before File Load", "Run before loading a new blend file"),
            ('load_post', "After File Load", "Run after loading a blend file"),
            ('object_bake_pre', "Before Object Bake", "Run before starting a bake job"),
            ('object_bake_complete', "After Object Bake", "Run after completing a bake job"),
            ('object_bake_cancel', "On Object Bake Cancel", "Run on canceling a bake job"),
            ('redo_pre', "Before Redo", "Run before loading a redo step"),
            ('redo_post', "After Redo", "Run after loading a redo step"),
            ('render_init', "On Render Init", "Run on initialization of a render job"),
            ('render_pre', "Before Render", "Run before rendering starts"),
            ('render_post', "After Render", "Run after rendering finishes"),
            ('render_write', "On Render Write", "Run after a render frame is written"),
            ('render_complete', "On Render Complete", "Run on completion of render job"),
            ('render_cancel', "On Render Cancel", "Run on canceling a render job"),
            ('save_pre', "Before Save", "Run before saving"),
            ('save_post', "After Save", "Run after saving"),
            ('undo_pre', "Before Undo", "Run before loading an undo step"),
            ('undo_post', "After Undo", "Run after loading an undo step"),
        ],
        update=trigger_save
    )
    file_filter: bpy.props.StringProperty(
        name="Include Filter",
        description="Optional pattern to restrict execution based on blend file name (e.g. *_rig.blend). Leave empty for all.",
        default="",
        update=trigger_save
    )
    file_exclude: bpy.props.StringProperty(
        name="Exclude Filter",
        description="Optional pattern to block execution based on blend file name (e.g. *_temp.blend). Leave empty to disable.",
        default="",
        update=trigger_save
    )
    enabled: bpy.props.BoolProperty(
        name="Enabled",
        default=True,
        update=trigger_save
    )

class AutomatonInheritedRule(bpy.types.PropertyGroup):
    """A read-only representation of a project rule inherited by a subpath, with a toggle for overriding."""
    script_file: bpy.props.StringProperty()
    handler_type: bpy.props.StringProperty()
    file_filter: bpy.props.StringProperty()
    file_exclude: bpy.props.StringProperty()
    enabled: bpy.props.BoolProperty(name="Enabled", default=True, update=trigger_save)
    is_inherited: bpy.props.BoolProperty(default=True)

class AutomatonDisabledRule(bpy.types.PropertyGroup):
    """Temporary storage for IDs of project rules that are disabled in a subpath."""
    rule_id: bpy.props.StringProperty()

class AutomatonLocalOverride(bpy.types.PropertyGroup):
    """Tracks triggers disabled for the current local blend file."""
    trigger_id: bpy.props.StringProperty()

class AutomatonSubpath(bpy.types.PropertyGroup):
    rel_path: bpy.props.StringProperty(
        name="Relative Subpath",
        description="Relative path from project root to apply specific triggers (e.g. assets/characters)",
        default="assets",
        update=trigger_save
    )
    rules: bpy.props.CollectionProperty(type=AutomatonRule)
    inherited_rules: bpy.props.CollectionProperty(type=AutomatonInheritedRule)
    # Temporary list to keep track of loaded disabled rules until UI syncs inherited_rules
    disabled_project_rules: bpy.props.CollectionProperty(type=AutomatonDisabledRule)
    expanded: bpy.props.BoolProperty(
        name="Expanded",
        default=True
    )

class AutomatonFolder(bpy.types.PropertyGroup):
    name: bpy.props.StringProperty(
        name="Project Name",
        description="Name of the project configuration",
        default="New Project",
        update=trigger_save
    )
    project_root: bpy.props.StringProperty(
        name="Project Root Directory",
        description="Choose the main root directory of your project",
        default="",
        subtype='DIR_PATH',
        update=auto_detect_scripts_path
    )
    scripts_rel_path: bpy.props.StringProperty(
        name="Scripts Sub-path",
        description="Relative path from project root to the scripts folder",
        default="automaton",
        update=trigger_load
    )
    rules: bpy.props.CollectionProperty(type=AutomatonRule)
    subpaths: bpy.props.CollectionProperty(type=AutomatonSubpath)
    expanded: bpy.props.BoolProperty(
        name="Expanded",
        default=True
    )


# ------------------------------------------------------------------------
#    Add-on Preferences
# ------------------------------------------------------------------------

def draw_rule_headers(layout):
    """Helper function to draw spreadsheet-style column headers for triggers."""
    h_row = layout.row(align=True)
    # Checkbox spacer
    h_row.label(text="", icon='BLANK1')
    
    prop_h = h_row.row(align=True)
    prop_h.column().label(text="Script")
    prop_h.column().label(text="Trigger")
    prop_h.column().label(text="Include Pattern")
    prop_h.column().label(text="Exclude Pattern")
    
    # Operator buttons spacers (Up, Down, Remove)
    h_row.label(text="", icon='BLANK1')
    h_row.label(text="", icon='BLANK1')
    h_row.label(text="", icon='BLANK1')

class AutomatonPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    
    panel_tab_name: bpy.props.StringProperty(
        name="Tab Name",
        description="Name of the N-Panel tab",
        default="Automaton",
        update=update_panel_category
    )
    show_in_view3d: bpy.props.BoolProperty(
        name="Show in 3D Viewport",
        description="Display the Automaton panel in the 3D Viewport",
        default=True
    )
    show_in_vse: bpy.props.BoolProperty(
        name="Show in Sequence Editor",
        description="Display the Automaton panel in the Video Sequence Editor",
        default=True
    )
    
    folders: bpy.props.CollectionProperty(type=AutomatonFolder)
    
    general_scripts_path: bpy.props.StringProperty(
        name="Global Scripts Directory",
        description="Path to scripts for files not matched to any specific project",
        subtype='DIR_PATH',
        update=trigger_load_general
    )
    general_rules: bpy.props.CollectionProperty(type=AutomatonRule)
    general_expanded: bpy.props.BoolProperty(
        name="Global Expanded",
        default=True
    )

    def draw(self, context):
        layout = self.layout
        
        # --- GENERAL PREFERENCES ---
        box = layout.box()
        box.label(text="General Settings", icon='PREFERENCES')
        
        row = box.row(align=True)
        row.prop(self, "panel_tab_name")
        
        row = box.row()
        row.prop(self, "show_in_view3d")
        row.prop(self, "show_in_vse")
        
        layout.separator()
        
        # --- GLOBAL CONFIGURATION ---
        box = layout.box()
        row = box.row(align=True)
        row.prop(self, "general_expanded", icon='TRIA_DOWN' if self.general_expanded else 'TRIA_RIGHT', text="", emboss=False)
        row.label(text="Global Configuration")
        
        if self.general_expanded:
            inner_box = box.box()
            gen_col = inner_box.column(align=True)
            gen_col.label(text="Applies to any blend file that does not match a configured project below.", icon='INFO')
            
            gen_split = inner_box.split(factor=0.3)
            gen_split.label(text="Scripts Directory:")
            gen_row = gen_split.row(align=True)
            gen_row.prop(self, "general_scripts_path", text="")
            clear_gen_op = gen_row.operator(AUTOMATON_OT_clear_string.bl_idname, icon='X', text="")
            clear_gen_op.target = "general_scripts_path"
            
            scripts_dir = bpy.path.abspath(self.general_scripts_path) if self.general_scripts_path else ""
            if not scripts_dir or not os.path.isdir(scripts_dir):
                inner_box.label(text="Please select a valid directory.", icon='ERROR')
            else:
                inner_box.separator()
                if len(self.general_rules) == 0:
                    inner_box.label(text="No global triggers set.", icon='INFO')
                else:
                    draw_rule_headers(inner_box)
                    
                for j, rule in enumerate(self.general_rules):
                    r_row = inner_box.row(align=True)
                    icon = 'CHECKBOX_HLT' if rule.enabled else 'CHECKBOX_DEHLT'
                    toggle_op = r_row.operator(AUTOMATON_OT_toggle_rule.bl_idname, text="", icon=icon, emboss=False)
                    toggle_op.folder_index = -1
                    toggle_op.subpath_index = -1
                    toggle_op.rule_index = j
                    toggle_op.is_inherited = False
                    
                    prop_row = r_row.row(align=True)
                    prop_row.enabled = rule.enabled
                    prop_row.prop(rule, "script_file", text="")
                    prop_row.prop(rule, "handler_type", text="")
                    prop_row.prop(rule, "file_filter", text="", icon='FILTER')
                    prop_row.prop(rule, "file_exclude", text="", icon='FILTER')
                    
                    up_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_UP')
                    up_op.folder_index = -1
                    up_op.subpath_index = -1
                    up_op.rule_index = j
                    up_op.direction = 'UP'
                    
                    down_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_DOWN')
                    down_op.folder_index = -1
                    down_op.subpath_index = -1
                    down_op.rule_index = j
                    down_op.direction = 'DOWN'
                    
                    rm_rule_op = r_row.operator(AUTOMATON_OT_remove_rule.bl_idname, text="", icon='X')
                    rm_rule_op.folder_index = -1
                    rm_rule_op.subpath_index = -1
                    rm_rule_op.rule_index = j
                    
                add_rule_op = inner_box.operator(AUTOMATON_OT_add_rule.bl_idname, text="Add Global Trigger", icon='ADD')
                add_rule_op.folder_index = -1
                add_rule_op.subpath_index = -1
                
        layout.separator()
        
        # --- PROJECT CONFIGURATION ---
        proj_col = layout.column(align=True)
        proj_col.label(text="Project Configurations:")
        proj_col.label(text="Triggers that apply only to blend files saved within a project's root folder.", icon='INFO')
        
        row = layout.row()
        row.operator("automaton.add_folder", text="Add Project", icon='ADD')
        
        if len(self.folders) == 0:
            layout.label(text="No projects configured. Add one to begin.", icon='INFO')
            return
            
        for i, folder in enumerate(self.folders):
            box = layout.box()
            
            row = box.row(align=True)
            row.prop(folder, "expanded", icon='TRIA_DOWN' if folder.expanded else 'TRIA_RIGHT', text="", emboss=False)
            row.prop(folder, "name", text="")
            
            remove_op = row.operator(AUTOMATON_OT_remove_folder.bl_idname, text="", icon='X')
            remove_op.index = i
            
            if folder.expanded:
                inner_box = box.box()
                
                root_split = inner_box.split(factor=0.3)
                root_split.label(text="Project Root:")
                root_row = root_split.row(align=True)
                root_row.prop(folder, "project_root", text="")
                clear_root_op = root_row.operator(AUTOMATON_OT_clear_string.bl_idname, icon='X', text="")
                clear_root_op.target = "project_root"
                clear_root_op.folder_index = i
                
                path_split = inner_box.split(factor=0.3)
                path_split.label(text="Scripts Sub-path:")
                path_row = path_split.row(align=True)
                path_row.prop(folder, "scripts_rel_path", text="")
                pick_op = path_row.operator("automaton.pick_path", icon='FILE_FOLDER', text="")
                pick_op.folder_index = i
                pick_op.subpath_index = -1
                clear_path_op = path_row.operator(AUTOMATON_OT_clear_string.bl_idname, icon='X', text="")
                clear_path_op.target = "scripts_rel_path"
                clear_path_op.folder_index = i
                
                scripts_dir = get_scripts_dir(folder)
                
                if not scripts_dir or not os.path.isdir(scripts_dir):
                    inner_box.label(text="Valid folder not found at combined path.", icon='ERROR')
                    continue
                    
                inner_box.separator()
                
                # --- ROOT TRIGGERS ---
                root_col = inner_box.column(align=True)
                root_col.label(text="Project Triggers:")
                root_col.label(text="Default scripts to run for this project. They are inherited by Subpaths.", icon='INFO')
                
                if len(folder.rules) == 0:
                    inner_box.label(text="No root triggers set.", icon='INFO')
                else:
                    draw_rule_headers(inner_box)
                    
                for j, rule in enumerate(folder.rules):
                    r_row = inner_box.row(align=True)
                    icon = 'CHECKBOX_HLT' if rule.enabled else 'CHECKBOX_DEHLT'
                    toggle_op = r_row.operator(AUTOMATON_OT_toggle_rule.bl_idname, text="", icon=icon, emboss=False)
                    toggle_op.folder_index = i
                    toggle_op.subpath_index = -1
                    toggle_op.rule_index = j
                    toggle_op.is_inherited = False
                    
                    prop_row = r_row.row(align=True)
                    prop_row.enabled = rule.enabled
                    prop_row.prop(rule, "script_file", text="")
                    prop_row.prop(rule, "handler_type", text="")
                    prop_row.prop(rule, "file_filter", text="", icon='FILTER')
                    prop_row.prop(rule, "file_exclude", text="", icon='FILTER')
                    
                    up_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_UP')
                    up_op.folder_index = i
                    up_op.subpath_index = -1
                    up_op.rule_index = j
                    up_op.direction = 'UP'
                    
                    down_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_DOWN')
                    down_op.folder_index = i
                    down_op.subpath_index = -1
                    down_op.rule_index = j
                    down_op.direction = 'DOWN'
                    
                    rm_rule_op = r_row.operator(AUTOMATON_OT_remove_rule.bl_idname, text="", icon='X')
                    rm_rule_op.folder_index = i
                    rm_rule_op.subpath_index = -1
                    rm_rule_op.rule_index = j
                    
                add_rule_op = inner_box.operator(AUTOMATON_OT_add_rule.bl_idname, text="Add Project Trigger", icon='ADD')
                add_rule_op.folder_index = i
                add_rule_op.subpath_index = -1
                
                # --- SUBPATHS ---
                inner_box.separator()
                sp_col = inner_box.column(align=True)
                sp_col.label(text="Subpath Triggers:")
                sp_col.label(text="Triggers defined here append to the project rules. Inherited rules can be disabled.", icon='INFO')
                
                for k, sp in enumerate(folder.subpaths):
                    sp_box = inner_box.box()
                    sp_row = sp_box.row(align=True)
                    sp_row.prop(sp, "expanded", icon='TRIA_DOWN' if sp.expanded else 'TRIA_RIGHT', text="", emboss=False)
                    sp_row.prop(sp, "rel_path", text="")
                    
                    pick_sp_op = sp_row.operator(AUTOMATON_OT_pick_path.bl_idname, icon='FILE_FOLDER', text="")
                    pick_sp_op.folder_index = i
                    pick_sp_op.subpath_index = k
                    
                    rm_sp_op = sp_row.operator(AUTOMATON_OT_remove_subpath.bl_idname, text="", icon='X')
                    rm_sp_op.folder_index = i
                    rm_sp_op.subpath_index = k
                    
                    if sp.expanded:
                        # Display Inherited Project Rules
                        if len(folder.rules) > 0:
                            sp_box.label(text="Inherited Project Triggers:", icon='LIBRARY_DATA_DIRECT')
                            draw_rule_headers(sp_box)
                            
                            for j, inh_rule in enumerate(sp.inherited_rules):
                                r_row = sp_box.row(align=True)
                                icon = 'CHECKBOX_HLT' if inh_rule.enabled else 'CHECKBOX_DEHLT'
                                toggle_op = r_row.operator(AUTOMATON_OT_toggle_rule.bl_idname, text="", icon=icon, emboss=False)
                                toggle_op.folder_index = i
                                toggle_op.subpath_index = k
                                toggle_op.rule_index = j
                                toggle_op.is_inherited = True
                                
                                handler_label = inh_rule.handler_type
                                try:
                                    # Try to get the enum display name
                                    handler_label = AutomatonRule.bl_rna.properties['handler_type'].enum_items[inh_rule.handler_type].name
                                except: pass
                                
                                prop_row = r_row.row(align=True)
                                prop_row.enabled = inh_rule.enabled
                                
                                script_display = os.path.splitext(inh_rule.script_file)[0]
                                
                                # Use columns to mimic the stretching of normal properties so it perfectly aligns with header
                                prop_row.column().label(text=script_display)
                                prop_row.column().label(text=handler_label)
                                prop_row.column().label(text=inh_rule.file_filter, icon='FILTER' if inh_rule.file_filter else 'NONE')
                                prop_row.column().label(text=inh_rule.file_exclude, icon='FILTER' if inh_rule.file_exclude else 'NONE')
                                
                                # Padding to match the width of Up/Down/Remove operator buttons on normal rules
                                r_row.label(text="", icon='BLANK1')
                                r_row.label(text="", icon='BLANK1')
                                r_row.label(text="", icon='BLANK1')
                                
                        sp_box.separator()
                        sp_box.label(text="Additional Subpath Triggers:", icon='PLUS')
                        
                        if len(sp.rules) == 0:
                            sp_box.label(text="No additional triggers set.", icon='INFO')
                        else:
                            draw_rule_headers(sp_box)
                            
                        for j, rule in enumerate(sp.rules):
                            r_row = sp_box.row(align=True)
                            icon = 'CHECKBOX_HLT' if rule.enabled else 'CHECKBOX_DEHLT'
                            toggle_op = r_row.operator(AUTOMATON_OT_toggle_rule.bl_idname, text="", icon=icon, emboss=False)
                            toggle_op.folder_index = i
                            toggle_op.subpath_index = k
                            toggle_op.rule_index = j
                            toggle_op.is_inherited = False
                            
                            prop_row = r_row.row(align=True)
                            prop_row.enabled = rule.enabled
                            prop_row.prop(rule, "script_file", text="")
                            prop_row.prop(rule, "handler_type", text="")
                            prop_row.prop(rule, "file_filter", text="", icon='FILTER')
                            prop_row.prop(rule, "file_exclude", text="", icon='FILTER')
                            
                            up_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_UP')
                            up_op.folder_index = i
                            up_op.subpath_index = k
                            up_op.rule_index = j
                            up_op.direction = 'UP'
                            
                            down_op = r_row.operator(AUTOMATON_OT_move_rule.bl_idname, text="", icon='TRIA_DOWN')
                            down_op.folder_index = i
                            down_op.subpath_index = k
                            down_op.rule_index = j
                            down_op.direction = 'DOWN'
                            
                            rm_rule_op = r_row.operator(AUTOMATON_OT_remove_rule.bl_idname, text="", icon='X')
                            rm_rule_op.folder_index = i
                            rm_rule_op.subpath_index = k
                            rm_rule_op.rule_index = j
                            
                        add_sp_rule_op = sp_box.operator(AUTOMATON_OT_add_rule.bl_idname, text="Add Subpath Trigger", icon='ADD')
                        add_sp_rule_op.folder_index = i
                        add_sp_rule_op.subpath_index = k
                        
                add_sp_op = inner_box.operator(AUTOMATON_OT_add_subpath.bl_idname, text="Add Subpath", icon='PLUS')
                add_sp_op.folder_index = i


# ------------------------------------------------------------------------
#    Operators
# ------------------------------------------------------------------------

class AUTOMATON_OT_run_script(bpy.types.Operator):
    """Run the selected python script"""
    bl_idname = "automaton.run_script"
    bl_label = "Run Script"
    
    filepath: bpy.props.StringProperty(subtype="FILE_PATH")

    def execute(self, context):
        if not os.path.exists(self.filepath):
            self.report({'ERROR'}, f"File not found: {self.filepath}")
            return {'CANCELLED'}
        
        try:
            with open(self.filepath, 'r', encoding='utf-8') as file:
                script_globals = globals().copy()
                script_globals["AUTOMATON_TRIGGER"] = "manual_run"
                script_globals["AUTOMATON_PROJECT"] = ""
                script_globals["AUTOMATON_SUBPATH"] = ""
                exec(compile(file.read(), self.filepath, 'exec'), script_globals)
            self.report({'INFO'}, f"Successfully ran: {os.path.basename(self.filepath)}")
        except Exception as e:
            self.report({'ERROR'}, f"Failed to run script: {e}")
            print(f"Error running {self.filepath}: {e}")
            
        return {'FINISHED'}


class AUTOMATON_OT_add_folder(bpy.types.Operator):
    """Add a new project"""
    bl_idname = "automaton.add_folder"
    bl_label = "Add Project"
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        
        kitsu_root = get_kitsu_project_root(context)
        kitsu_already_used = False
        
        if kitsu_root:
            try:
                abs_kitsu = os.path.normcase(os.path.abspath(bpy.path.abspath(kitsu_root)))
                for existing_folder in prefs.folders:
                    if existing_folder.project_root:
                        abs_existing = os.path.normcase(os.path.abspath(bpy.path.abspath(existing_folder.project_root)))
                        if abs_existing == abs_kitsu:
                            kitsu_already_used = True
                            break
            except Exception:
                pass
        
        folder = prefs.folders.add()
        folder.name = "New Project"
        
        if kitsu_root and not kitsu_already_used:
            folder.project_root = kitsu_root
                
        return {'FINISHED'}


class AUTOMATON_OT_remove_folder(bpy.types.Operator):
    """Remove a project"""
    bl_idname = "automaton.remove_folder"
    bl_label = "Remove Project"
    
    index: bpy.props.IntProperty()
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        prefs.folders.remove(self.index)
        return {'FINISHED'}


class AUTOMATON_OT_add_subpath(bpy.types.Operator):
    """Add a new subpath to the project"""
    bl_idname = "automaton.add_subpath"
    bl_label = "Add Subpath"
    
    folder_index: bpy.props.IntProperty()
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        folder = prefs.folders[self.folder_index]
        folder.subpaths.add()
        save_config(context, folder)
        return {'FINISHED'}


class AUTOMATON_OT_remove_subpath(bpy.types.Operator):
    """Remove a subpath from the project"""
    bl_idname = "automaton.remove_subpath"
    bl_label = "Remove Subpath"
    
    folder_index: bpy.props.IntProperty()
    subpath_index: bpy.props.IntProperty()
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        folder = prefs.folders[self.folder_index]
        folder.subpaths.remove(self.subpath_index)
        save_config(context, folder)
        return {'FINISHED'}


class AUTOMATON_OT_add_rule(bpy.types.Operator):
    """Add a new automated trigger rule"""
    bl_idname = "automaton.add_rule"
    bl_label = "Add Rule"
    
    folder_index: bpy.props.IntProperty(default=-1)
    subpath_index: bpy.props.IntProperty(default=-1)
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        if self.folder_index == -1:
            prefs.general_rules.add()
            save_general_config(context, prefs)
        else:
            folder = prefs.folders[self.folder_index]
            if self.subpath_index == -1:
                folder.rules.add()
            else:
                folder.subpaths[self.subpath_index].rules.add()
            save_config(context, folder)
        return {'FINISHED'}


class AUTOMATON_OT_remove_rule(bpy.types.Operator):
    """Remove an automated trigger rule"""
    bl_idname = "automaton.remove_rule"
    bl_label = "Remove Rule"
    
    folder_index: bpy.props.IntProperty(default=-1)
    subpath_index: bpy.props.IntProperty(default=-1)
    rule_index: bpy.props.IntProperty()
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        if self.folder_index == -1:
            prefs.general_rules.remove(self.rule_index)
            save_general_config(context, prefs)
        else:
            folder = prefs.folders[self.folder_index]
            if self.subpath_index == -1:
                folder.rules.remove(self.rule_index)
            else:
                folder.subpaths[self.subpath_index].rules.remove(self.rule_index)
            save_config(context, folder)
        return {'FINISHED'}


class AUTOMATON_OT_move_rule(bpy.types.Operator):
    """Move a rule up or down in the execution order"""
    bl_idname = "automaton.move_rule"
    bl_label = "Move Rule"
    
    folder_index: bpy.props.IntProperty(default=-1)
    subpath_index: bpy.props.IntProperty(default=-1)
    rule_index: bpy.props.IntProperty()
    direction: bpy.props.EnumProperty(items=[('UP', 'Up', ''), ('DOWN', 'Down', '')])
    
    def execute(self, context):
        prefs = context.preferences.addons.get(__package__)
        if not prefs:
            return {'CANCELLED'}
        prefs = prefs.preferences
        
        if self.folder_index == -1:
            collection = prefs.general_rules
        else:
            folder = prefs.folders[self.folder_index]
            if self.subpath_index == -1:
                collection = folder.rules
            else:
                collection = folder.subpaths[self.subpath_index].rules
                
        new_index = self.rule_index - 1 if self.direction == 'UP' else self.rule_index + 1
        
        if 0 <= new_index < len(collection):
            collection.move(self.rule_index, new_index)
            
            # Save configuration to apply sorting
            if self.folder_index == -1:
                save_general_config(context, prefs)
            else:
                save_config(context, folder)
                
        return {'FINISHED'}


class AUTOMATON_OT_toggle_rule(bpy.types.Operator):
    """Toggle the enabled state of an automated rule"""
    bl_idname = "automaton.toggle_rule"
    bl_label = "Toggle Rule"
    
    folder_index: bpy.props.IntProperty(default=-1)
    subpath_index: bpy.props.IntProperty(default=-1)
    rule_index: bpy.props.IntProperty()
    is_inherited: bpy.props.BoolProperty(default=False)
    
    def execute(self, context):
        prefs = context.preferences.addons.get(__package__)
        if not prefs:
            return {'CANCELLED'}
            
        prefs = prefs.preferences
        
        try:
            if self.folder_index == -1:
                rule = prefs.general_rules[self.rule_index]
                rule.enabled = not rule.enabled
            else:
                folder = prefs.folders[self.folder_index]
                if self.subpath_index == -1:
                    rule = folder.rules[self.rule_index]
                    rule.enabled = not rule.enabled
                else:
                    sp = folder.subpaths[self.subpath_index]
                    if self.is_inherited:
                        rule = sp.inherited_rules[self.rule_index]
                        rule.enabled = not rule.enabled
                    else:
                        rule = sp.rules[self.rule_index]
                        rule.enabled = not rule.enabled
        except IndexError:
            pass # Failsafe just in case rule was deleted but UI hadn't updated
            
        return {'FINISHED'}


class AUTOMATON_OT_clear_string(bpy.types.Operator):
    """Clear the path"""
    bl_idname = "automaton.clear_string"
    bl_label = "Clear Path"
    
    target: bpy.props.StringProperty()
    folder_index: bpy.props.IntProperty(default=-1)
    
    def execute(self, context):
        prefs = context.preferences.addons.get(__package__)
        if not prefs:
            return {'CANCELLED'}
        prefs = prefs.preferences
        
        if self.target == "general_scripts_path":
            prefs.general_scripts_path = ""
        elif self.folder_index >= 0:
            folder = prefs.folders[self.folder_index]
            if self.target == "project_root":
                folder.project_root = ""
            elif self.target == "scripts_rel_path":
                folder.scripts_rel_path = ""
                
        return {'FINISHED'}


class AUTOMATON_OT_toggle_local_trigger(bpy.types.Operator):
    """Toggle whether a trigger is allowed to run in the current blend file"""
    bl_idname = "automaton.toggle_local_trigger"
    bl_label = "Toggle Local Trigger"
    
    trigger_id: bpy.props.StringProperty()
    
    def execute(self, context):
        scene = context.scene
        idx = -1
        
        for i, item in enumerate(scene.automaton_disabled_triggers):
            if item.trigger_id == self.trigger_id:
                idx = i
                break
        
        if idx != -1:
            scene.automaton_disabled_triggers.remove(idx)
        else:
            new_item = scene.automaton_disabled_triggers.add()
            new_item.trigger_id = self.trigger_id
            
        return {'FINISHED'}


class AUTOMATON_OT_pick_path(bpy.types.Operator):
    """Select a folder using the file browser and save it as a relative path"""
    bl_idname = "automaton.pick_path"
    bl_label = "Pick Folder"
    
    directory: bpy.props.StringProperty(subtype="DIR_PATH", options={'SKIP_SAVE'})
    folder_index: bpy.props.IntProperty(options={'HIDDEN', 'SKIP_SAVE'})
    subpath_index: bpy.props.IntProperty(default=-1, options={'HIDDEN', 'SKIP_SAVE'})
    
    def invoke(self, context, event):
        prefs = context.preferences.addons[__package__].preferences
        folder = prefs.folders[self.folder_index]
        
        current_dir = bpy.path.abspath(folder.project_root) if folder.project_root else "//"
        
        if self.subpath_index == -1:
            # We are picking a scripts sub-path
            target_dir = get_scripts_dir(folder)
            if target_dir and os.path.exists(target_dir):
                current_dir = target_dir
        else:
            # We are picking a subpath
            sp = folder.subpaths[self.subpath_index]
            if current_dir and sp.rel_path:
                combined = os.path.normpath(os.path.join(current_dir, sp.rel_path))
                if os.path.isdir(combined):
                    current_dir = combined
                    
        if current_dir and not current_dir.endswith(os.sep):
            current_dir += os.sep
            
        self.directory = current_dir
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
        
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        folder = prefs.folders[self.folder_index]
        
        if folder.project_root:
            try:
                abs_root = os.path.abspath(bpy.path.abspath(folder.project_root))
                abs_dir = os.path.abspath(bpy.path.abspath(self.directory))
                rel = os.path.relpath(abs_dir, abs_root)
                rel = rel.replace('\\', '/')
                if rel == ".":
                    rel = ""
                result_path = rel
            except ValueError:
                result_path = self.directory
        else:
            result_path = self.directory
            
        if self.subpath_index == -1:
            folder.scripts_rel_path = result_path
        else:
            folder.subpaths[self.subpath_index].rel_path = result_path
            
        return {'FINISHED'}


# ------------------------------------------------------------------------
#    Panels
# ------------------------------------------------------------------------

class AUTOMATON_PT_panel_base:
    """Base class containing logic for Automaton N-Panels."""
    bl_label = "Automaton Scripts"
    bl_region_type = 'UI'
    bl_category = 'Automaton'

    def draw_scripts_box(self, layout, context, scripts_dir, rules, title):
        """Helper to draw the execution box for a scripts directory."""
        py_files = [f for f in os.listdir(scripts_dir) if f.endswith('.py')]
        if not py_files:
            return False
            
        # Filter files: only show scripts that are part of the current subpath's rules
        # We don't check for specific trigger matching or file patterns, just the subpath association.
        valid_scripts = {}
        for py_file in py_files:
            script_rules = [r for r in rules if r.script_file == py_file]
            if script_rules:
                valid_scripts[py_file] = script_rules

        if not valid_scripts:
            return False
            
        box = layout.box()
        box.label(text=title, icon='FILE_FOLDER')
        
        col = box.column()
        scene = context.scene
        disabled_local = [d.trigger_id for d in scene.automaton_disabled_triggers]

        for py_file in sorted(valid_scripts.keys()):
            script_box = col.box()
            full_path = os.path.join(scripts_dir, py_file)
            display_name = os.path.splitext(py_file)[0]
            
            # Execution button
            op = script_box.operator(AUTOMATON_OT_run_script.bl_idname, text=display_name, icon='PLAY')
            op.filepath = full_path
            
            # Look up active triggers to display them under the script button
            active_triggers = [r for r in valid_scripts[py_file] if getattr(r, 'enabled', True)]
            for r in active_triggers:
                trigger_id = f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}"
                
                is_disabled = trigger_id in disabled_local
                
                try:
                    trigger_name = r.bl_rna.properties['handler_type'].enum_items[r.handler_type].name
                except (KeyError, AttributeError):
                    trigger_name = r.handler_type
                    
                if getattr(r, 'file_filter', ''):
                    trigger_name += f" [In: {r.file_filter}]"
                if getattr(r, 'file_exclude', ''):
                    trigger_name += f" [Ex: {r.file_exclude}]"
                    
                trigger_row = script_box.row(align=True)
                
                # Local Blend File Toggle
                icon = 'CHECKBOX_DEHLT' if is_disabled else 'CHECKBOX_HLT'
                toggle_op = trigger_row.operator(AUTOMATON_OT_toggle_local_trigger.bl_idname, text="", icon=icon, emboss=False)
                toggle_op.trigger_id = trigger_id
                
                info_row = trigger_row.row()
                info_row.enabled = not is_disabled
                info_row.alignment = 'LEFT'
                info_row.label(text=f"Trigger: {trigger_name}", icon='TIME')
        return True

    def draw(self, context):
        layout = self.layout
        prefs = context.preferences.addons.get(__package__)
        
        if not prefs:
            return
            
        prefs = prefs.preferences
        matched_project = False
        abs_blend_path = ""
        
        if bpy.data.filepath:
            abs_blend_path = os.path.normcase(os.path.abspath(bpy.path.abspath(bpy.data.filepath)))
            for folder in prefs.folders:
                if folder.project_root:
                    abs_project_root = os.path.normcase(os.path.abspath(bpy.path.abspath(folder.project_root)))
                    if not abs_project_root.endswith(os.sep):
                        abs_project_root += os.sep
                    if abs_blend_path.startswith(abs_project_root):
                        matched_project = True
                        break
                        
        has_valid_scripts = False
        
        # 1. Active Project Scripts
        for folder in prefs.folders:
            if not folder.project_root or not abs_blend_path:
                continue
                
            abs_project_root = os.path.normcase(os.path.abspath(bpy.path.abspath(folder.project_root)))
            if not abs_project_root.endswith(os.sep):
                abs_project_root += os.sep
                
            if not abs_blend_path.startswith(abs_project_root):
                continue
                
            scripts_dir = get_scripts_dir(folder)
            if scripts_dir and os.path.isdir(scripts_dir):
                # Check for deeper subpath rules that should override/append the root rules
                active_rules = []
                best_sp_match_len = -1
                best_sp = None
                
                for sp in folder.subpaths:
                    if not sp.rel_path: continue
                    abs_sp = os.path.normcase(os.path.abspath(os.path.join(bpy.path.abspath(folder.project_root), sp.rel_path)))
                    if not abs_sp.endswith(os.sep): abs_sp += os.sep
                    if abs_blend_path.startswith(abs_sp):
                        if len(abs_sp) > best_sp_match_len:
                            best_sp_match_len = len(abs_sp)
                            best_sp = sp
                            
                if best_sp:
                    disabled_ids = [f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}" for r in best_sp.inherited_rules if not r.enabled]
                    # Also check the temporary disabled list just in case UI hasn't synced yet
                    disabled_ids.extend([d.rule_id for d in best_sp.disabled_project_rules])
                    
                    for r in folder.rules:
                        r_id = f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}"
                        if r_id not in disabled_ids:
                            active_rules.append(r)
                    for r in best_sp.rules:
                        active_rules.append(r)
                else:
                    active_rules = [r for r in folder.rules]
                
                title = folder.name if folder.name else (os.path.basename(scripts_dir) or scripts_dir)
                if self.draw_scripts_box(layout, context, scripts_dir, active_rules, title):
                    has_valid_scripts = True
                    
        # 2. Global Scripts (Only if no project match)
        if not matched_project and prefs.general_scripts_path:
            scripts_dir = bpy.path.abspath(prefs.general_scripts_path)
            if scripts_dir and os.path.isdir(scripts_dir):
                if self.draw_scripts_box(layout, context, scripts_dir, prefs.general_rules, f"Global: {os.path.basename(scripts_dir) or scripts_dir}"):
                    has_valid_scripts = True

        if len(prefs.folders) == 0 and not prefs.general_scripts_path:
            layout.label(text="No configuration added.", icon='ERROR')
            layout.operator("preferences.addon_show", text="Open Preferences").module = __package__
            return
            
        if not has_valid_scripts:
            layout.label(text="No python scripts found for current context.")

class AUTOMATON_PT_view3d_panel(AUTOMATON_PT_panel_base, bpy.types.Panel):
    """Creates a Panel in the 3D Viewport N-Panel"""
    bl_idname = "AUTOMATON_PT_view3d_panel"
    bl_space_type = 'VIEW_3D'

    @classmethod
    def poll(cls, context):
        prefs = context.preferences.addons.get(__package__)
        if prefs:
            return prefs.preferences.show_in_view3d
        return True

class AUTOMATON_PT_vse_panel(AUTOMATON_PT_panel_base, bpy.types.Panel):
    """Creates a Panel in the Video Sequence Editor N-Panel"""
    bl_idname = "AUTOMATON_PT_vse_panel"
    bl_space_type = 'SEQUENCE_EDITOR'

    @classmethod
    def poll(cls, context):
        prefs = context.preferences.addons.get(__package__)
        if prefs:
            return prefs.preferences.show_in_vse
        return True


# ------------------------------------------------------------------------
#    App Handlers logic
# ------------------------------------------------------------------------

def execute_triggers(scripts_dir, handler_name, rules_list, project_name="", subpath=""):
    """Executes python scripts from the parsed JSON rules list"""
    scene = bpy.context.scene
    disabled_local_ids = []
    if scene and hasattr(scene, "automaton_disabled_triggers"):
        disabled_local_ids = [d.trigger_id for d in scene.automaton_disabled_triggers]
        
    current_file = bpy.data.filepath
    current_filename = os.path.basename(current_file) if current_file else ""

    for rule in rules_list:
        if rule.get('enabled', True) and rule.get('handler_type') == handler_name:
            script_name = rule.get('script_file')
            if not script_name or script_name == 'NONE':
                continue
            
            # Check file inclusion filter via fnmatch
            file_filter = rule.get('file_filter', "")
            if file_filter:
                if not current_filename or not fnmatch.fnmatch(current_filename, file_filter):
                    continue
            
            # Check file exclusion filter via fnmatch
            file_exclude = rule.get('file_exclude', "")
            if file_exclude:
                if current_filename and fnmatch.fnmatch(current_filename, file_exclude):
                    continue
            
            # Check local file override
            trigger_id = f"{script_name}:{handler_name}:{file_filter}:{file_exclude}"
            if trigger_id in disabled_local_ids:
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
                except Exception as e:
                    print(f"Automaton Error [{handler_name}]: Failed to run {script_name}")
                    traceback.print_exc()

def run_automated_scripts(handler_name):
    """Determines context and routes execution properly."""
    addon_prefs = bpy.context.preferences.addons.get(__package__)
    if not addon_prefs:
        return
        
    prefs = addon_prefs.preferences
    matched_project = False
    abs_blend_path = ""
    
    if bpy.data.filepath:
        abs_blend_path = os.path.normcase(os.path.abspath(bpy.path.abspath(bpy.data.filepath)))
        
    # 1. Evaluate Projects
    for folder in prefs.folders:
        if not folder.project_root:
            continue
            
        if not abs_blend_path:
            continue
            
        abs_project_root = os.path.normcase(os.path.abspath(bpy.path.abspath(folder.project_root)))
        if not abs_project_root.endswith(os.sep):
            abs_project_root += os.sep
            
        if abs_blend_path.startswith(abs_project_root):
            matched_project = True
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
                    
                    for sp in subpaths:
                        rel = sp.get("rel_path", "")
                        if not rel: continue
                        abs_sp = os.path.normcase(os.path.abspath(os.path.join(bpy.path.abspath(folder.project_root), rel)))
                        if not abs_sp.endswith(os.sep): abs_sp += os.sep
                        
                        if abs_blend_path.startswith(abs_sp):
                            if len(abs_sp) > best_sp_match_len:
                                best_sp_match_len = len(abs_sp)
                                best_sp_data = sp
                                
                    rules_to_run = []
                    if best_sp_data is not None:
                        # Fetch disabled state from the subpath JSON data
                        disabled_items = best_sp_data.get("inherited_overrides", [])
                        disabled_ids = [f"{d.get('script_file')}:{d.get('handler_type')}:{d.get('file_filter', '')}:{d.get('file_exclude', '')}" for d in disabled_items if not d.get('enabled', True)]
                        
                        for r in root_rules:
                            r_id = f"{r.get('script_file')}:{r.get('handler_type')}:{r.get('file_filter', '')}:{r.get('file_exclude', '')}"
                            if r_id not in disabled_ids:
                                rules_to_run.append(r)
                        rules_to_run.extend(best_sp_data.get("rules", []))
                    else:
                        rules_to_run = root_rules
                        
                    execute_triggers(
                        scripts_dir, 
                        handler_name, 
                        rules_to_run, 
                        project_name=folder.name, 
                        subpath=best_sp_data.get("rel_path", "") if best_sp_data else ""
                    )
            
    # 2. Evaluate Global Rules (Only if no project matched)
    if not matched_project and prefs.general_scripts_path:
        scripts_dir = bpy.path.abspath(prefs.general_scripts_path)
        if scripts_dir:
            config_path = get_config_path(scripts_dir)
            if config_path and os.path.exists(config_path):
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    rules_to_run = data if isinstance(data, list) else data.get("rules", [])
                    execute_triggers(scripts_dir, handler_name, rules_to_run, project_name="GLOBAL", subpath="")
                except: pass

# We use generic *args and **kwargs to safely wrap handlers that pass different arguments
@bpy.app.handlers.persistent
def handler_animation_playback_pre(*args, **kwargs): run_automated_scripts('animation_playback_pre')

@bpy.app.handlers.persistent
def handler_animation_playback_post(*args, **kwargs): run_automated_scripts('animation_playback_post')

@bpy.app.handlers.persistent
def handler_blend_import_pre(*args, **kwargs): run_automated_scripts('blend_import_pre')

@bpy.app.handlers.persistent
def handler_blend_import_post(*args, **kwargs): run_automated_scripts('blend_import_post')

@bpy.app.handlers.persistent
def handler_composite_pre(*args, **kwargs): run_automated_scripts('composite_pre')

@bpy.app.handlers.persistent
def handler_composite_post(*args, **kwargs): run_automated_scripts('composite_post')

@bpy.app.handlers.persistent
def handler_composite_cancel(*args, **kwargs): run_automated_scripts('composite_cancel')

@bpy.app.handlers.persistent
def handler_depsgraph_update_pre(*args, **kwargs): run_automated_scripts('depsgraph_update_pre')

@bpy.app.handlers.persistent
def handler_depsgraph_update_post(*args, **kwargs): run_automated_scripts('depsgraph_update_post')

@bpy.app.handlers.persistent
def handler_frame_change_pre(*args, **kwargs): run_automated_scripts('frame_change_pre')

@bpy.app.handlers.persistent
def handler_frame_change_post(*args, **kwargs): run_automated_scripts('frame_change_post')

@bpy.app.handlers.persistent
def handler_load_pre(*args, **kwargs): run_automated_scripts('load_pre')

@bpy.app.handlers.persistent
def handler_load_post(*args, **kwargs): run_automated_scripts('load_post')

@bpy.app.handlers.persistent
def handler_object_bake_pre(*args, **kwargs): run_automated_scripts('object_bake_pre')

@bpy.app.handlers.persistent
def handler_object_bake_complete(*args, **kwargs): run_automated_scripts('object_bake_complete')

@bpy.app.handlers.persistent
def handler_object_bake_cancel(*args, **kwargs): run_automated_scripts('object_bake_cancel')

@bpy.app.handlers.persistent
def handler_redo_pre(*args, **kwargs): run_automated_scripts('redo_pre')

@bpy.app.handlers.persistent
def handler_redo_post(*args, **kwargs): run_automated_scripts('redo_post')

@bpy.app.handlers.persistent
def handler_render_init(*args, **kwargs): run_automated_scripts('render_init')

@bpy.app.handlers.persistent
def handler_render_pre(*args, **kwargs): run_automated_scripts('render_pre')

@bpy.app.handlers.persistent
def handler_render_post(*args, **kwargs): run_automated_scripts('render_post')

@bpy.app.handlers.persistent
def handler_render_write(*args, **kwargs): run_automated_scripts('render_write')

@bpy.app.handlers.persistent
def handler_render_complete(*args, **kwargs): run_automated_scripts('render_complete')

@bpy.app.handlers.persistent
def handler_render_cancel(*args, **kwargs): run_automated_scripts('render_cancel')

@bpy.app.handlers.persistent
def handler_save_pre(*args, **kwargs): run_automated_scripts('save_pre')

@bpy.app.handlers.persistent
def handler_save_post(*args, **kwargs): run_automated_scripts('save_post')

@bpy.app.handlers.persistent
def handler_undo_pre(*args, **kwargs): run_automated_scripts('undo_pre')

@bpy.app.handlers.persistent
def handler_undo_post(*args, **kwargs): run_automated_scripts('undo_post')


# List of all registered handlers to streamline registration and unregistration
HANDLER_DEFINITIONS = [
    ('animation_playback_pre', handler_animation_playback_pre),
    ('animation_playback_post', handler_animation_playback_post),
    ('blend_import_pre', handler_blend_import_pre),
    ('blend_import_post', handler_blend_import_post),
    ('composite_pre', handler_composite_pre),
    ('composite_post', handler_composite_post),
    ('composite_cancel', handler_composite_cancel),
    ('depsgraph_update_pre', handler_depsgraph_update_pre),
    ('depsgraph_update_post', handler_depsgraph_update_post),
    ('frame_change_pre', handler_frame_change_pre),
    ('frame_change_post', handler_frame_change_post),
    ('load_pre', handler_load_pre),
    ('load_post', handler_load_post),
    ('object_bake_pre', handler_object_bake_pre),
    ('object_bake_complete', handler_object_bake_complete),
    ('object_bake_cancel', handler_object_bake_cancel),
    ('redo_pre', handler_redo_pre),
    ('redo_post', handler_redo_post),
    ('render_init', handler_render_init),
    ('render_pre', handler_render_pre),
    ('render_post', handler_render_post),
    ('render_write', handler_render_write),
    ('render_complete', handler_render_complete),
    ('render_cancel', handler_render_cancel),
    ('save_pre', handler_save_pre),
    ('save_post', handler_save_post),
    ('undo_pre', handler_undo_pre),
    ('undo_post', handler_undo_post),
]

def register_handlers():
    for name, func in HANDLER_DEFINITIONS:
        handler_list = getattr(bpy.app.handlers, name, None)
        if handler_list is not None:
            handler_list.append(func)

def unregister_handlers():
    for name, func in HANDLER_DEFINITIONS:
        handler_list = getattr(bpy.app.handlers, name, None)
        if handler_list is not None and func in handler_list:
            handler_list.remove(func)


# ------------------------------------------------------------------------
#    Registration
# ------------------------------------------------------------------------

def sync_ui_with_configs():
    """Timer callback to sync the preferences UI with shared JSON configs on load."""
    prefs = bpy.context.preferences.addons.get(__package__)
    if prefs and hasattr(prefs, 'preferences'):
        addon_prefs = prefs.preferences
        
        if AUTOMATON_PT_view3d_panel.bl_category != addon_prefs.panel_tab_name:
            update_panel_category(addon_prefs, bpy.context)
        
        # Auto-setup from Kitsu if no projects exist
        if len(addon_prefs.folders) == 0:
            kitsu_root = get_kitsu_project_root(bpy.context)
            if kitsu_root:
                folder = addon_prefs.folders.add()
                folder.project_root = kitsu_root
                
        for folder in addon_prefs.folders:
            load_config(bpy.context, folder)
            
        if addon_prefs.general_scripts_path:
            load_general_config(bpy.context, addon_prefs)
            
    return None

classes = (
    AutomatonRule,
    AutomatonInheritedRule,
    AutomatonDisabledRule,
    AutomatonLocalOverride,
    AutomatonSubpath,
    AutomatonFolder,
    AutomatonPreferences,
    AUTOMATON_OT_run_script,
    AUTOMATON_OT_add_folder,
    AUTOMATON_OT_remove_folder,
    AUTOMATON_OT_add_subpath,
    AUTOMATON_OT_remove_subpath,
    AUTOMATON_OT_add_rule,
    AUTOMATON_OT_remove_rule,
    AUTOMATON_OT_move_rule,
    AUTOMATON_OT_toggle_rule,
    AUTOMATON_OT_clear_string,
    AUTOMATON_OT_toggle_local_trigger,
    AUTOMATON_OT_pick_path,
    AUTOMATON_PT_view3d_panel,
    AUTOMATON_PT_vse_panel,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    
    bpy.types.Scene.automaton_disabled_triggers = bpy.props.CollectionProperty(type=AutomatonLocalOverride)
    
    register_handlers()
    # Execute sync once shortly after addon loads
    bpy.app.timers.register(sync_ui_with_configs, first_interval=0.1)

def unregister():
    if bpy.app.timers.is_registered(sync_ui_with_configs):
        bpy.app.timers.unregister(sync_ui_with_configs)
    
    del bpy.types.Scene.automaton_disabled_triggers
    
    unregister_handlers()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

if __name__ == "__main__":
    register()