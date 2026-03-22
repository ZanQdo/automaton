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
            code_obj = core.get_compiled_script(self.filepath)
            if code_obj:
                script_globals = {
                    "__builtins__": __builtins__,
                    "bpy": bpy,
                    "AUTOMATON_TRIGGER": "manual_run",
                    "AUTOMATON_SCOPE": "",
                    "AUTOMATON_ARGS": (),
                    "AUTOMATON_KWARGS": {}
                }
                exec(code_obj, script_globals)
                self.report({'INFO'}, f"Successfully ran: {os.path.basename(self.filepath)}")
            else:
                self.report({'ERROR'}, f"Failed to compile script: {os.path.basename(self.filepath)}")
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

class AUTOMATON_OT_add_rule(bpy.types.Operator):
    bl_idname = "automaton.add_rule"
    bl_label = "Add Rule"
    bl_description = "Add a new rule to the list"
    folder_index: bpy.props.IntProperty()
    
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        folder.rules.add()
        folder.active_rule_index = len(folder.rules) - 1
        core.save_config(context, folder)
        return {'FINISHED'}

class AUTOMATON_OT_duplicate_rule(bpy.types.Operator):
    bl_idname = "automaton.duplicate_rule"
    bl_label = "Duplicate Rule"
    bl_description = "Duplicate the currently selected rule"
    folder_index: bpy.props.IntProperty()
    
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        idx = folder.active_rule_index
        
        if 0 <= idx < len(folder.rules):
            source_rule = folder.rules[idx]
            new_rule = folder.rules.add()
            
            # Copy properties
            new_rule.script_file = source_rule.script_file
            new_rule.handler_type = source_rule.handler_type
            new_rule.dir_scope_include = source_rule.dir_scope_include
            new_rule.dir_scope_exclude = source_rule.dir_scope_exclude
            new_rule.file_filter = source_rule.file_filter
            new_rule.file_exclude = source_rule.file_exclude
            new_rule.cooldown_hours = source_rule.cooldown_hours
            new_rule.enabled = source_rule.enabled
            
            folder.active_rule_index = len(folder.rules) - 1
            core.save_config(context, folder)
            
        return {'FINISHED'}

class AUTOMATON_OT_remove_rule(bpy.types.Operator):
    bl_idname = "automaton.remove_rule"
    bl_label = "Remove Rule"
    bl_description = "Delete the currently selected rule"
    folder_index: bpy.props.IntProperty()
    
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        idx = folder.active_rule_index
        if 0 <= idx < len(folder.rules):
            folder.rules.remove(idx)
            folder.active_rule_index = max(0, idx - 1)
        core.save_config(context, folder)
        return {'FINISHED'}

class AUTOMATON_OT_move_rule(bpy.types.Operator):
    bl_idname = "automaton.move_rule"
    bl_label = "Move Rule"
    bl_description = "Move the selected rule up or down in the list"
    folder_index: bpy.props.IntProperty()
    direction: bpy.props.EnumProperty(items=[('UP', 'Up', ''), ('DOWN', 'Down', '')])
    
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        active_idx = folder.active_rule_index
        new_idx = active_idx - 1 if self.direction == 'UP' else active_idx + 1
        
        if 0 <= new_idx < len(folder.rules) and 0 <= active_idx < len(folder.rules):
            folder.rules.move(active_idx, new_idx)
            folder.active_rule_index = new_idx
            core.save_config(context, folder)
                
        return {'FINISHED'}

class AUTOMATON_OT_clear_string(bpy.types.Operator):
    bl_idname = "automaton.clear_string"
    bl_label = "Clear Path"
    bl_description = "Clear the current text field"
    target: bpy.props.StringProperty()
    folder_index: bpy.props.IntProperty()
    is_rule_prop: bpy.props.BoolProperty(default=False)
    
    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        
        if self.is_rule_prop:
            if 0 <= folder.active_rule_index < len(folder.rules):
                rule = folder.rules[folder.active_rule_index]
                setattr(rule, self.target, "")
        else:
            if self.target == "project_root":
                folder.project_root = ""
            elif self.target == "scripts_rel_path":
                folder.scripts_rel_path = ""
        return {'FINISHED'}

class AUTOMATON_OT_toggle_local_rule(bpy.types.Operator):
    bl_idname = "automaton.toggle_local_rule"
    bl_label = "Toggle Local Rule"
    bl_description = "Enable or disable this rule strictly for the current blend file scene"
    rule_id: bpy.props.StringProperty()
    
    def execute(self, context):
        scene = context.scene
        idx = -1
        for i, item in enumerate(scene.automaton_disabled_rules):
            if item.rule_id == self.rule_id:
                idx = i
                break
        if idx != -1:
            scene.automaton_disabled_rules.remove(idx)
        else:
            new_item = scene.automaton_disabled_rules.add()
            new_item.rule_id = self.rule_id
        return {'FINISHED'}

class AUTOMATON_OT_pick_absolute_path(bpy.types.Operator):
    bl_idname = "automaton.pick_absolute_path"
    bl_label = "Pick Folder"
    bl_description = "Open a file browser to select an absolute directory path"
    directory: bpy.props.StringProperty(subtype="DIR_PATH", options={'SKIP_SAVE'})
    target: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    folder_index: bpy.props.IntProperty(options={'HIDDEN', 'SKIP_SAVE'})

    def invoke(self, context, event):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        folder = prefs.folders[self.folder_index]
        current_dir = "//"
        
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
        
        folder = prefs.folders[self.folder_index]
        if self.target == "project_root":
            folder.project_root = self.directory
        return {'FINISHED'}

class AUTOMATON_OT_pick_path(bpy.types.Operator):
    bl_idname = "automaton.pick_path"
    bl_label = "Pick Folder"
    bl_description = "Open a file browser to select a directory path relative to the root folder"
    directory: bpy.props.StringProperty(subtype="DIR_PATH", options={'SKIP_SAVE'})
    target: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    folder_index: bpy.props.IntProperty(options={'HIDDEN', 'SKIP_SAVE'})
    
    def invoke(self, context, event):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        current_dir = bpy.path.abspath(folder.project_root) if folder.project_root else "//"
        target_dir = core.get_scripts_dir(folder)
        if target_dir and os.path.exists(target_dir):
            current_dir = target_dir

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
        
        if self.target == "scripts_rel_path":
            folder.scripts_rel_path = result_path
            
        return {'FINISHED'}

class AUTOMATON_OT_pick_rule_path(bpy.types.Operator):
    bl_idname = "automaton.pick_rule_path"
    bl_label = "Pick Folder"
    bl_description = "Select a directory path relative to the project root"
    directory: bpy.props.StringProperty(subtype="DIR_PATH", options={'SKIP_SAVE'})
    prop_name: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    folder_index: bpy.props.IntProperty(options={'HIDDEN', 'SKIP_SAVE'})
    
    def invoke(self, context, event):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        current_dir = bpy.path.abspath(folder.project_root) if folder.project_root else "//"
        
        # Try to start at the currently set path
        if 0 <= folder.active_rule_index < len(folder.rules):
            rule = folder.rules[folder.active_rule_index]
            current_val = getattr(rule, self.prop_name, "")
            
            if current_val:
                # Remove leading //
                rel = current_val[2:] if current_val.startswith('//') else current_val
                combined = os.path.normpath(os.path.join(current_dir, rel))
                if os.path.exists(combined):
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
        
        result_path = self.directory
        if folder.project_root:
            try:
                abs_root = os.path.abspath(bpy.path.abspath(folder.project_root))
                abs_dir = os.path.abspath(bpy.path.abspath(self.directory))
                rel = os.path.relpath(abs_dir, abs_root)
                rel = rel.replace('\\', '/')
                if rel == ".":
                    rel = ""
                
                if rel:
                    result_path = "//" + rel
                else:
                    result_path = "//"
            except ValueError:
                result_path = self.directory
        
        if 0 <= folder.active_rule_index < len(folder.rules):
            rule = folder.rules[folder.active_rule_index]
            setattr(rule, self.prop_name, result_path)
            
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

class AUTOMATON_OT_dry_run_rule(bpy.types.Operator):
    bl_idname = "automaton.dry_run_rule"
    bl_label = "Dry Run Target List"
    bl_description = "Check system console for a list of all files targeted by this rule"
    
    folder_index: bpy.props.IntProperty()
    rule_index: bpy.props.IntProperty()

    def execute(self, context):
        addon = context.preferences.addons.get(__package__)
        if not addon: return {'CANCELLED'}
        prefs = addon.preferences
        
        folder = prefs.folders[self.folder_index]
        rule = folder.rules[self.rule_index]
        
        if not folder.project_root:
            self.report({'WARNING'}, "Project root is not set.")
            return {'CANCELLED'}
            
        abs_root = bpy.path.abspath(folder.project_root)
        if not os.path.isdir(abs_root):
            self.report({'WARNING'}, "Invalid project root directory.")
            return {'CANCELLED'}
            
        matched_files = []
        
        # Optimize Directory Traversal using os.scandir and an iterative stack
        dirs_to_scan = [abs_root]
        
        while dirs_to_scan:
            current_dir = dirs_to_scan.pop()
            try:
                with os.scandir(current_dir) as it:
                    for entry in it:
                        # Ignore hidden directories/files to speed up traversal
                        if entry.name.startswith('.'):
                            continue
                        
                        if entry.is_dir(follow_symlinks=False):
                            dirs_to_scan.append(entry.path)
                        elif entry.is_file() and entry.name.endswith(".blend"):
                            filepath = entry.path
                            if core.check_rule_conditions(
                                folder, filepath, 
                                rule.file_filter, rule.file_exclude, 
                                rule.dir_scope_include, rule.dir_scope_exclude
                            ):
                                matched_files.append(filepath)
            except (PermissionError, OSError):
                # Silently skip directories we don't have access to
                pass
                        
        if not matched_files:
            self.report({'INFO'}, "Dry run: No files matched these conditions.")
        else:
            print(f"\n--- Automaton Dry Run: [{rule.handler_type}] {rule.script_file} ---")
            print(f"Project Root: {abs_root}")
            for f in matched_files:
                print(f"  Match: {f}")
            print(f"--- Total Files Targeted: {len(matched_files)} ---\n")
            self.report({'INFO'}, f"Dry run: Found {len(matched_files)} files. Check System Console for list.")
            
        return {'FINISHED'}

classes = (
    AUTOMATON_OT_run_script,
    AUTOMATON_OT_add_folder,
    AUTOMATON_OT_remove_folder,
    AUTOMATON_OT_add_rule,
    AUTOMATON_OT_duplicate_rule,
    AUTOMATON_OT_remove_rule,
    AUTOMATON_OT_move_rule,
    AUTOMATON_OT_clear_string,
    AUTOMATON_OT_toggle_local_rule,
    AUTOMATON_OT_pick_absolute_path,
    AUTOMATON_OT_pick_path,
    AUTOMATON_OT_pick_rule_path,
    AUTOMATON_OT_cooldown_icon,
    AUTOMATON_OT_filter_icon,
    AUTOMATON_OT_dry_run_rule,
)