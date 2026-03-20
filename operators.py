import bpy
import os
from . import core

# ------------------------------------------------------------------------
#    Operators
# ------------------------------------------------------------------------

class AUTOMATON_OT_run_script(bpy.types.Operator):
    bl_idname = "automaton.run_script"
    bl_label = "Run Script"
    bl_description = "Manually execute this script right now"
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
    bl_idname = "automaton.add_folder"
    bl_label = "Add Project"
    bl_description = "Create a new project configuration"
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        kitsu_root = core.get_kitsu_project_root(context)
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
    bl_idname = "automaton.remove_folder"
    bl_label = "Remove Project"
    bl_description = "Delete this project configuration"
    index: bpy.props.IntProperty()
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        prefs.folders.remove(self.index)
        return {'FINISHED'}

class AUTOMATON_OT_add_subpath(bpy.types.Operator):
    bl_idname = "automaton.add_subpath"
    bl_label = "Add Subpath"
    bl_description = "Add a new relative directory to apply specific overrides"
    folder_index: bpy.props.IntProperty()
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        folder.subpaths.add()
        folder.active_subpath_index = len(folder.subpaths) - 1
        core.save_config(context, folder)
        return {'FINISHED'}

class AUTOMATON_OT_remove_subpath(bpy.types.Operator):
    bl_idname = "automaton.remove_subpath"
    bl_label = "Remove Subpath"
    bl_description = "Delete this subpath and its local triggers"
    folder_index: bpy.props.IntProperty()
    subpath_index: bpy.props.IntProperty()
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        folder.subpaths.remove(self.subpath_index)
        folder.active_subpath_index = max(0, folder.active_subpath_index - 1)
        core.save_config(context, folder)
        return {'FINISHED'}

class AUTOMATON_OT_add_rule(bpy.types.Operator):
    bl_idname = "automaton.add_rule"
    bl_label = "Add Rule"
    bl_description = "Add a new trigger rule to the list"
    folder_index: bpy.props.IntProperty(default=-1)
    subpath_index: bpy.props.IntProperty(default=-1)
    
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        if self.folder_index == -1:
            prefs.general_rules.add()
            prefs.general_active_index = len(prefs.general_rules) - 1
            core.save_general_config(context, prefs)
        else:
            folder = prefs.folders[self.folder_index]
            if self.subpath_index == -1:
                folder.rules.add()
                folder.active_rule_index = len(folder.rules) - 1
            else:
                sp = folder.subpaths[self.subpath_index]
                sp.rules.add()
                sp.active_rule_index = len(sp.rules) - 1
            core.save_config(context, folder)
        return {'FINISHED'}

class AUTOMATON_OT_remove_rule(bpy.types.Operator):
    bl_idname = "automaton.remove_rule"
    bl_label = "Remove Rule"
    bl_description = "Delete the currently selected trigger rule"
    folder_index: bpy.props.IntProperty(default=-1)
    subpath_index: bpy.props.IntProperty(default=-1)
    
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        if self.folder_index == -1:
            idx = prefs.general_active_index
            if 0 <= idx < len(prefs.general_rules):
                prefs.general_rules.remove(idx)
                prefs.general_active_index = max(0, idx - 1)
            core.save_general_config(context, prefs)
        else:
            folder = prefs.folders[self.folder_index]
            if self.subpath_index == -1:
                idx = folder.active_rule_index
                if 0 <= idx < len(folder.rules):
                    folder.rules.remove(idx)
                    folder.active_rule_index = max(0, idx - 1)
            else:
                sp = folder.subpaths[self.subpath_index]
                idx = sp.active_rule_index
                if 0 <= idx < len(sp.rules):
                    sp.rules.remove(idx)
                    sp.active_rule_index = max(0, idx - 1)
            core.save_config(context, folder)
        return {'FINISHED'}

class AUTOMATON_OT_move_rule(bpy.types.Operator):
    bl_idname = "automaton.move_rule"
    bl_label = "Move Rule"
    bl_description = "Move the selected trigger rule up or down in the list"
    folder_index: bpy.props.IntProperty(default=-1)
    subpath_index: bpy.props.IntProperty(default=-1)
    direction: bpy.props.EnumProperty(items=[('UP', 'Up', ''), ('DOWN', 'Down', '')])
    
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        collection = None
        active_idx = 0
        
        if self.folder_index == -1:
            collection = prefs.general_rules
            active_idx = prefs.general_active_index
        else:
            folder = prefs.folders[self.folder_index]
            if self.subpath_index == -1:
                collection = folder.rules
                active_idx = folder.active_rule_index
            else:
                sp = folder.subpaths[self.subpath_index]
                collection = sp.rules
                active_idx = sp.active_rule_index
                
        if collection is None:
            return {'CANCELLED'}
            
        new_idx = active_idx - 1 if self.direction == 'UP' else active_idx + 1
        
        if 0 <= new_idx < len(collection) and 0 <= active_idx < len(collection):
            collection.move(active_idx, new_idx)
            
            # Update the active index to follow the moved item
            if self.folder_index == -1:
                prefs.general_active_index = new_idx
                core.save_general_config(context, prefs)
            else:
                folder = prefs.folders[self.folder_index]
                if self.subpath_index == -1:
                    folder.active_rule_index = new_idx
                else:
                    folder.subpaths[self.subpath_index].active_rule_index = new_idx
                core.save_config(context, folder)
                
        return {'FINISHED'}

class AUTOMATON_OT_clear_string(bpy.types.Operator):
    bl_idname = "automaton.clear_string"
    bl_label = "Clear Path"
    bl_description = "Clear the current text field"
    target: bpy.props.StringProperty()
    folder_index: bpy.props.IntProperty(default=-1)
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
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
    bl_idname = "automaton.toggle_local_trigger"
    bl_label = "Toggle Local Trigger"
    bl_description = "Enable or disable this trigger strictly for the current blend file scene"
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
    bl_idname = "automaton.pick_path"
    bl_label = "Pick Folder"
    bl_description = "Open a file browser to select a directory path relative to the root folder"
    directory: bpy.props.StringProperty(subtype="DIR_PATH", options={'SKIP_SAVE'})
    folder_index: bpy.props.IntProperty(options={'HIDDEN', 'SKIP_SAVE'})
    subpath_index: bpy.props.IntProperty(default=-1, options={'HIDDEN', 'SKIP_SAVE'})
    def invoke(self, context, event):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        current_dir = bpy.path.abspath(folder.project_root) if folder.project_root else "//"
        if self.subpath_index == -1:
            target_dir = core.get_scripts_dir(folder)
            if target_dir and os.path.exists(target_dir):
                current_dir = target_dir
        else:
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
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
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

class AUTOMATON_OT_pick_absolute_path(bpy.types.Operator):
    bl_idname = "automaton.pick_absolute_path"
    bl_label = "Pick Folder"
    bl_description = "Open a file browser to select an absolute directory path"
    directory: bpy.props.StringProperty(subtype="DIR_PATH", options={'SKIP_SAVE'})
    target: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    folder_index: bpy.props.IntProperty(default=-1, options={'HIDDEN', 'SKIP_SAVE'})

    def invoke(self, context, event):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        current_dir = "//"
        
        if self.target == "general_scripts_path":
            if prefs.general_scripts_path:
                current_dir = bpy.path.abspath(prefs.general_scripts_path)
        elif self.folder_index >= 0:
            folder = prefs.folders[self.folder_index]
            if self.target == "project_root" and folder.project_root:
                current_dir = bpy.path.abspath(folder.project_root)
                
        if current_dir and not current_dir.endswith(os.sep):
            current_dir += os.sep
            
        self.directory = current_dir
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
        
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        if self.target == "general_scripts_path":
            prefs.general_scripts_path = self.directory
        elif self.folder_index >= 0:
            folder = prefs.folders[self.folder_index]
            if self.target == "project_root":
                folder.project_root = self.directory
        return {'FINISHED'}

class AUTOMATON_OT_cooldown_icon(bpy.types.Operator):
    bl_idname = "automaton.cooldown_icon"
    bl_label = "Cooldown"
    bl_description = "Cooldown tooltip"
    bl_options = {'INTERNAL'}
    
    message: bpy.props.StringProperty()
    
    @classmethod
    def description(cls, context, properties):
        if properties and properties.message:
            return properties.message
        return "Cooldown Info"
        
    def execute(self, context):
        return {'FINISHED'}

class AUTOMATON_OT_filter_icon(bpy.types.Operator):
    bl_idname = "automaton.filter_icon"
    bl_label = "Filters"
    bl_description = "Filters tooltip"
    bl_options = {'INTERNAL'}
    
    message: bpy.props.StringProperty()
    
    @classmethod
    def description(cls, context, properties):
        if properties and properties.message:
            return properties.message
        return "Filters Info"
        
    def execute(self, context):
        return {'FINISHED'}

classes = (
    AUTOMATON_OT_run_script,
    AUTOMATON_OT_add_folder,
    AUTOMATON_OT_remove_folder,
    AUTOMATON_OT_add_subpath,
    AUTOMATON_OT_remove_subpath,
    AUTOMATON_OT_add_rule,
    AUTOMATON_OT_remove_rule,
    AUTOMATON_OT_move_rule,
    AUTOMATON_OT_clear_string,
    AUTOMATON_OT_toggle_local_trigger,
    AUTOMATON_OT_pick_path,
    AUTOMATON_OT_pick_absolute_path,
    AUTOMATON_OT_cooldown_icon,
    AUTOMATON_OT_filter_icon,
)