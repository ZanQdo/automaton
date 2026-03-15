import bpy
import os
import traceback
import json

_is_loading_config = False

# ------------------------------------------------------------------------
#    JSON Configuration Handlers
# ------------------------------------------------------------------------

def get_config_path(scripts_dir):
    """Returns the path to the shared config file within the scripts directory."""
    if not scripts_dir or not os.path.isdir(bpy.path.abspath(scripts_dir)):
        return None
    return os.path.join(bpy.path.abspath(scripts_dir), 'automaton_config.json')

def save_config(context, folder):
    """Writes the current rules and target dir for a specific folder into its JSON file."""
    config_path = get_config_path(folder.path)
    if not config_path: 
        return
        
    data = {
        "target_dir": folder.target_dir,
        "rules": []
    }
    
    for rule in folder.rules:
        data["rules"].append({
            "script_file": rule.script_file,
            "handler_type": rule.handler_type,
            "enabled": rule.enabled
        })
        
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"Automaton: Error saving config for {folder.path}: {e}")

def load_config(context, folder):
    """Reads the shared JSON file for a specific folder and updates the local UI."""
    global _is_loading_config
    config_path = get_config_path(folder.path)
    
    _is_loading_config = True
    folder.rules.clear()
    
    if config_path and os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # Handle migration from older versions where the config was just a list
            if isinstance(data, list):
                rules_data = data
                folder.target_dir = ""
            else:
                rules_data = data.get("rules", [])
                folder.target_dir = data.get("target_dir", "")
                
            for item in rules_data:
                rule = folder.rules.add()
                rule.script_file = item.get("script_file", "NONE")
                rule.handler_type = item.get("handler_type", "load_post")
                rule.enabled = item.get("enabled", True)
        except Exception as e:
            print(f"Automaton: Error loading config for {folder.path}: {e}")
            
    _is_loading_config = False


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
    
    # Check if self is a Folder or a Rule to know which config to save
    if hasattr(self, "rules"):  # It is an AutomatonFolder
        save_config(context, self)
    elif hasattr(self, "script_file"):  # It is an AutomatonRule
        for folder in prefs.folders:
            for rule in folder.rules:
                if rule.as_pointer() == self.as_pointer():
                    save_config(context, folder)
                    return

def trigger_load(self, context):
    """Callback to load rules immediately when a folder path is changed"""
    global _is_loading_config
    if _is_loading_config:
        return
    if hasattr(self, "rules"): # Ensure self is an AutomatonFolder
        load_config(context, self)

def get_available_scripts(self, context):
    """Callback to populate the EnumProperty with scripts from the parent directory."""
    items = [("NONE", "None", "No script selected")]
    try:
        prefs = context.preferences.addons[__package__].preferences
        
        # Locate the parent folder for this rule
        parent_folder = None
        for folder in prefs.folders:
            for rule in folder.rules:
                if rule.as_pointer() == self.as_pointer():
                    parent_folder = folder
                    break
            if parent_folder:
                break
                
        if parent_folder and parent_folder.path:
            scripts_dir = bpy.path.abspath(parent_folder.path)
            if os.path.isdir(scripts_dir):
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
    enabled: bpy.props.BoolProperty(
        name="Enabled",
        default=True,
        update=trigger_save
    )

class AutomatonFolder(bpy.types.PropertyGroup):
    path: bpy.props.StringProperty(
        name="Scripts Folder",
        description="Choose the folder containing automation Python scripts",
        default="",
        subtype='DIR_PATH',
        update=trigger_load
    )
    target_dir: bpy.props.StringProperty(
        name="Limit to Dir",
        description="Optional: Only run this folder's rules if the current blend file is in this directory or subdirectories",
        subtype='DIR_PATH',
        default="",
        update=trigger_save
    )
    rules: bpy.props.CollectionProperty(type=AutomatonRule)
    expanded: bpy.props.BoolProperty(
        name="Expanded",
        default=True
    )


# ------------------------------------------------------------------------
#    Add-on Preferences
# ------------------------------------------------------------------------

class AutomatonPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    
    folders: bpy.props.CollectionProperty(type=AutomatonFolder)

    def draw(self, context):
        layout = self.layout
        
        row = layout.row()
        row.label(text="Automation Environments (Folders):")
        row.operator("automaton.add_folder", text="Add Environment", icon='ADD')
        
        if len(self.folders) == 0:
            layout.label(text="No environments configured. Add one to begin.", icon='INFO')
            return
            
        for i, folder in enumerate(self.folders):
            box = layout.box()
            
            # Header
            row = box.row(align=True)
            row.prop(folder, "expanded", icon='TRIA_DOWN' if folder.expanded else 'TRIA_RIGHT', text="", emboss=False)
            row.prop(folder, "path", text="")
            
            remove_op = row.operator(AUTOMATON_OT_remove_folder.bl_idname, text="", icon='X')
            remove_op.index = i
            
            if folder.expanded:
                inner_box = box.box()
                scripts_dir = bpy.path.abspath(folder.path)
                
                if not scripts_dir or not os.path.isdir(scripts_dir):
                    inner_box.label(text="Please select a valid folder path above.", icon='ERROR')
                    continue
                    
                inner_box.prop(folder, "target_dir", text="Target Project Dir")
                inner_box.separator()
                
                if len(folder.rules) == 0:
                    inner_box.label(text="No triggers set.", icon='INFO')
                    
                for j, rule in enumerate(folder.rules):
                    r_row = inner_box.row(align=True)
                    r_row.prop(rule, "enabled", text="")
                    r_row.prop(rule, "script_file", text="")
                    r_row.prop(rule, "handler_type", text="")
                    
                    rm_rule_op = r_row.operator(AUTOMATON_OT_remove_rule.bl_idname, text="", icon='X')
                    rm_rule_op.folder_index = i
                    rm_rule_op.rule_index = j
                    
                add_rule_op = inner_box.operator(AUTOMATON_OT_add_rule.bl_idname, text="Add Trigger", icon='ADD')
                add_rule_op.folder_index = i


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
                exec(compile(file.read(), self.filepath, 'exec'), globals())
            self.report({'INFO'}, f"Successfully ran: {os.path.basename(self.filepath)}")
        except Exception as e:
            self.report({'ERROR'}, f"Failed to run script: {e}")
            print(f"Error running {self.filepath}: {e}")
            
        return {'FINISHED'}


class AUTOMATON_OT_add_folder(bpy.types.Operator):
    """Add a new script folder environment"""
    bl_idname = "automaton.add_folder"
    bl_label = "Add Folder"
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        prefs.folders.add()
        return {'FINISHED'}


class AUTOMATON_OT_remove_folder(bpy.types.Operator):
    """Remove a script folder environment"""
    bl_idname = "automaton.remove_folder"
    bl_label = "Remove Folder"
    
    index: bpy.props.IntProperty()
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        prefs.folders.remove(self.index)
        return {'FINISHED'}


class AUTOMATON_OT_add_rule(bpy.types.Operator):
    """Add a new automated trigger rule to the folder"""
    bl_idname = "automaton.add_rule"
    bl_label = "Add Rule"
    
    folder_index: bpy.props.IntProperty()
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        folder = prefs.folders[self.folder_index]
        folder.rules.add()
        save_config(context, folder)
        return {'FINISHED'}


class AUTOMATON_OT_remove_rule(bpy.types.Operator):
    """Remove an automated trigger rule from the folder"""
    bl_idname = "automaton.remove_rule"
    bl_label = "Remove Rule"
    
    folder_index: bpy.props.IntProperty()
    rule_index: bpy.props.IntProperty()
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        folder = prefs.folders[self.folder_index]
        folder.rules.remove(self.rule_index)
        save_config(context, folder)
        return {'FINISHED'}


# ------------------------------------------------------------------------
#    Panels
# ------------------------------------------------------------------------

class AUTOMATON_PT_main_panel(bpy.types.Panel):
    """Creates a Panel in the 3D Viewport N-Panel"""
    bl_label = "Automaton Scripts"
    bl_idname = "AUTOMATON_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Automaton'

    def draw(self, context):
        layout = self.layout
        prefs = context.preferences.addons.get(__package__)
        
        if not prefs:
            return
            
        prefs = prefs.preferences
        
        if len(prefs.folders) == 0:
            layout.label(text="No script environments added.", icon='ERROR')
            layout.operator("preferences.addon_show", text="Open Preferences").module = __package__
            return
            
        has_valid_scripts = False
        
        for folder in prefs.folders:
            scripts_dir = bpy.path.abspath(folder.path)
            
            if not scripts_dir or not os.path.isdir(scripts_dir):
                continue
                
            # Check directory filtering if a target directory was provided for this folder
            if folder.target_dir:
                if not bpy.data.filepath:
                    continue  # The file is unsaved, so it can't match a target directory
                
                # Get absolute paths to ensure accurate comparisons
                abs_blend_path = os.path.normcase(os.path.abspath(bpy.path.abspath(bpy.data.filepath)))
                abs_target_dir = os.path.normcase(os.path.abspath(bpy.path.abspath(folder.target_dir)))
                
                # Append OS separator to the target dir so we don't partially match folder names 
                if not abs_target_dir.endswith(os.sep):
                    abs_target_dir += os.sep
                    
                if not abs_blend_path.startswith(abs_target_dir):
                    continue  # Blend file is not within the target directory or its subdirectories

            py_files = [f for f in os.listdir(scripts_dir) if f.endswith('.py')]
            if not py_files:
                continue
                
            has_valid_scripts = True
            
            box = layout.box()
            box.label(text=os.path.basename(scripts_dir) or scripts_dir, icon='FILE_FOLDER')
            
            # Use column layout instead of forced alignment to allow for inner grouping
            col = box.column()
            for py_file in sorted(py_files):
                script_box = col.box()
                full_path = os.path.join(scripts_dir, py_file)
                display_name = os.path.splitext(py_file)[0]
                
                # Execution button
                op = script_box.operator(AUTOMATON_OT_run_script.bl_idname, text=display_name, icon='PLAY')
                op.filepath = full_path
                
                # Look up active triggers for this specific script
                active_triggers = [r for r in folder.rules if r.script_file == py_file and r.enabled]
                if active_triggers:
                    for r in active_triggers:
                        # Extract the human-readable Enum name if possible
                        try:
                            trigger_name = r.bl_rna.properties['handler_type'].enum_items[r.handler_type].name
                        except KeyError:
                            trigger_name = r.handler_type
                            
                        trigger_row = script_box.row()
                        trigger_row.alignment = 'LEFT'
                        trigger_row.label(text=f"Trigger: {trigger_name}", icon='TIME')

        if not has_valid_scripts:
            layout.label(text="No python scripts found in configured folders.")


# ------------------------------------------------------------------------
#    App Handlers logic
# ------------------------------------------------------------------------

def run_automated_scripts(handler_name):
    """Reads directly from the JSON files to execute mapped scripts, ignoring local user prefs."""
    addon_prefs = bpy.context.preferences.addons.get(__package__)
    if not addon_prefs:
        return
        
    prefs = addon_prefs.preferences
    
    for folder in prefs.folders:
        scripts_dir = bpy.path.abspath(folder.path)
        config_path = get_config_path(scripts_dir)
        
        if not config_path or not os.path.exists(config_path):
            continue

        # Direct JSON Read (Pulls latest shared rules instantly)
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            print(f"Automaton: Failed to read shared config {config_path} | {e}")
            continue
            
        if isinstance(data, list):
            rules = data
            target_dir = ""
        else:
            rules = data.get("rules", [])
            target_dir = data.get("target_dir", "")
            
        # Check directory filtering if a target directory was provided for this folder
        if target_dir:
            if not bpy.data.filepath:
                continue  # The file is unsaved, so it can't match a target directory
            
            # Get absolute paths to ensure accurate comparisons
            abs_blend_path = os.path.normcase(os.path.abspath(bpy.path.abspath(bpy.data.filepath)))
            abs_target_dir = os.path.normcase(os.path.abspath(bpy.path.abspath(target_dir)))
            
            # Append OS separator to the target dir so we don't partially match folder names 
            # e.g., /project1 wouldn't accidentally match /project10
            if not abs_target_dir.endswith(os.sep):
                abs_target_dir += os.sep
                
            if not abs_blend_path.startswith(abs_target_dir):
                continue  # Blend file is not within the target directory or its subdirectories
                
        # Run triggered scripts from this folder
        for rule in rules:
            if rule.get('enabled', True) and rule.get('handler_type') == handler_name:
                script_name = rule.get('script_file')
                if not script_name or script_name == 'NONE':
                    continue
                    
                filepath = os.path.join(scripts_dir, script_name)
                if os.path.exists(filepath):
                    try:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            exec(compile(f.read(), filepath, 'exec'), globals())
                    except Exception as e:
                        print(f"Automaton Error [{handler_name}]: Failed to run {script_name}")
                        traceback.print_exc()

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
    if prefs:
        for folder in prefs.preferences.folders:
            load_config(bpy.context, folder)
    return None

classes = (
    AutomatonRule,
    AutomatonFolder,
    AutomatonPreferences,
    AUTOMATON_OT_run_script,
    AUTOMATON_OT_add_folder,
    AUTOMATON_OT_remove_folder,
    AUTOMATON_OT_add_rule,
    AUTOMATON_OT_remove_rule,
    AUTOMATON_PT_main_panel,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    register_handlers()
    # Execute sync once shortly after addon loads
    bpy.app.timers.register(sync_ui_with_configs, first_interval=0.1)

def unregister():
    if bpy.app.timers.is_registered(sync_ui_with_configs):
        bpy.app.timers.unregister(sync_ui_with_configs)
    unregister_handlers()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

if __name__ == "__main__":
    register()