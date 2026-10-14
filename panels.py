import bpy
import os
from . import core

# ------------------------------------------------------------------------
#    Panels
# ------------------------------------------------------------------------

class AUTOMATON_PT_panel_base:
    bl_label = "Automaton Scripts"
    bl_region_type = 'UI'
    bl_category = 'Automaton'

    def draw_target_tree(self, layout, scripts_dir, target, py_files, py_dirs):
        """Recursively draws the folder and file tree with a split layout (Label | Action)."""
        def draw_node(parent_layout, parent_path, depth):
            direct_dirs = []
            for d in py_dirs:
                if d == '.': continue
                if parent_path == '':
                    if '/' not in d:
                        direct_dirs.append(d)
                else:
                    if d.startswith(parent_path) and '/' not in d[len(parent_path):]:
                        direct_dirs.append(d)
            
            direct_files = []
            for f in py_files:
                if parent_path == '':
                    if '/' not in f:
                        direct_files.append(f)
                else:
                    if f.startswith(parent_path) and '/' not in f[len(parent_path):]:
                        direct_files.append(f)
                        
            for d in sorted(direct_dirs):
                name = os.path.basename(d)
                
                # Split the row (90% for label to prevent cutoff, 10% for the button)
                split = parent_layout.split(factor=0.90)
                
                # Left Side: Indentation and Label
                left_row = split.row(align=True)
                if depth > 0:
                    left_row.separator(factor=depth * 1.5)
                left_row.label(text=name, icon='FILE_FOLDER')
                
                # Right Side: Action Button anchored firmly to the right margin
                right_row = split.row(align=True)
                right_row.alignment = 'RIGHT'
                op = right_row.operator("automaton.run_script", text="", icon='PLAY')
                op.filepath = os.path.normpath(os.path.join(scripts_dir, d))
                
                # Recurse with increased depth
                draw_node(parent_layout, d + '/', depth + 1)
                
            for f in sorted(direct_files):
                name = os.path.splitext(os.path.basename(f))[0]
                
                split = parent_layout.split(factor=0.90)
                
                # Left Side: Indentation and Label
                left_row = split.row(align=True)
                if depth > 0:
                    left_row.separator(factor=depth * 1.5)
                left_row.label(text=name, icon='FILE_SCRIPT')
                
                # Right Side: Action Button anchored firmly to the right margin
                right_row = split.row(align=True)
                right_row.alignment = 'RIGHT'
                op = right_row.operator("automaton.run_script", text="", icon='PLAY')
                op.filepath = os.path.normpath(os.path.join(scripts_dir, f))

        parent_path = "" if target == './' else target
        
        # Start tree with depth 1
        draw_node(layout, parent_path, depth=1)


    def draw_scripts_box(self, layout, context, scripts_dir, active_rules, title):
        # Uses a throttled cached directory read instead of blocking disk I/O
        try:
            py_files, py_dirs = core.get_cached_items(scripts_dir)
            all_targets = py_files + [d + '/' for d in py_dirs]
        except ValueError:
            # Fallback if old cache format is still in memory during reload
            return False
            
        if not all_targets:
            return False
            
        valid_scripts = {}
        for target in all_targets:
            script_rules = [r for r in active_rules if r.script_file == target]
            if script_rules:
                valid_scripts[target] = script_rules

        if not valid_scripts:
            return False
            
        header_row = layout.row()
        header_row.label(text=title)
        
        col = layout.column()
        scene = context.scene
        disabled_local = [d.rule_id for d in scene.automaton_disabled_rules]

        for target in sorted(valid_scripts.keys()):
            # Encapsulate the entire target block in a box for root-level separation
            root_box = col.box()
            script_col = root_box.column(align=True)
            
            full_path = os.path.normpath(os.path.join(scripts_dir, target))
            
            if target.endswith('/'):
                if target == './':
                    display_name = "All Scripts"
                else:
                    display_name = target[:-1]
                label_icon = 'FILE_FOLDER'
            else:
                display_name = os.path.splitext(target)[0]
                label_icon = 'FILE_SCRIPT'
            
            # Root Level Split Row
            root_split = script_col.split(factor=0.90)
            root_split.scale_y = 1.2  # Make the root target slightly taller
            
            # Left Side: Root Label
            left_root = root_split.row(align=True)
            left_root.label(text=display_name, icon=label_icon)
            
            # Right Side: Root Action Button anchored firmly to the right margin
            right_root = root_split.row(align=True)
            right_root.alignment = 'RIGHT'
            op = right_root.operator("automaton.run_script", text="", icon='PLAY')
            op.filepath = full_path
            
            rule_list = [r for r in valid_scripts[target] if getattr(r, 'enabled', True)]
            if rule_list:
                # Add a small padding before the triggers
                script_col.separator(factor=0.5)
                for r in rule_list:
                    # Hide 'none' trigger rules from the N-panel list
                    if getattr(r, 'handler_type', '') == 'none':
                        continue
                        
                    rule_id = core.get_rule_id(r)
                    is_disabled = rule_id in disabled_local
                    
                    try:
                        rule_trigger_name = r.bl_rna.properties['handler_type'].enum_items[r.handler_type].name
                    except (KeyError, AttributeError):
                        rule_trigger_name = r.handler_type
                        
                    rule_row = script_col.row(align=True)
                    
                    icon = 'CHECKBOX_DEHLT' if is_disabled else 'CHECKBOX_HLT'
                    toggle_op = rule_row.operator("automaton.toggle_local_rule", text="", icon=icon, emboss=False)
                    toggle_op.rule_id = rule_id
                    
                    info_row = rule_row.row(align=True)
                    info_row.enabled = not is_disabled
                    
                    # Optional Icons (Session & Cooldown)
                    if getattr(r, 'once_per_session', False):
                        info_row.operator("automaton.session_icon", text="", icon='TEMP', emboss=False).message = "Runs only once until Blender is restarted"
                        
                    if getattr(r, 'cooldown_hours', 0.0) > 0.0:
                        cd = getattr(r, 'cooldown_hours', 0.0)
                        info_row.operator("automaton.cooldown_icon", text="", icon='TIME', emboss=False).message = f"Every {cd:g}h"
                        
                    info_row.label(text=rule_trigger_name)
                    
            # List individual scripts and subdirectories underneath the directory target recursively
            if target.endswith('/'):
                script_col.separator(factor=0.5)
                self.draw_target_tree(script_col, scripts_dir, target, py_files, py_dirs)
            
        layout.separator()
        return True

    def draw(self, context):
        layout = self.layout
        addon = context.preferences.addons.get(__package__)
        if not addon: return
        prefs = addon.preferences
        
        if not hasattr(bpy.data, "project") or not bpy.data.project:
            layout.label(text="No active project.", icon='ERROR')
            layout.label(text="Automaton requires a Blender Project.")
            return

        current_file = bpy.data.filepath
        
        # Pre-calculate to avoid redundant math inside the loop
        filename = os.path.basename(current_file) if current_file else ""
        filepath_norm = os.path.normcase(os.path.abspath(current_file)).replace('\\', '/') if current_file else ""
        
        has_valid_scripts = False
        
        config = prefs.project_config
        scripts_dir = core.get_scripts_dir()
        
        if scripts_dir and os.path.isdir(scripts_dir):
            project_root_norm = ""
            if hasattr(bpy.data, "project") and bpy.data.project and bpy.data.project.root_path:
                project_root_norm = os.path.normcase(os.path.abspath(bpy.path.abspath(bpy.data.project.root_path))).replace('\\', '/')
                if not project_root_norm.endswith('/'):
                    project_root_norm += '/'
                    
            precalc_paths = (filename, filepath_norm, project_root_norm)
                
            active_rules = []
            for rule in config.rules:
                if core.check_rule_conditions(config, current_file, rule.file_filter, rule.file_exclude, rule.dir_scope_include, rule.dir_scope_exclude, rule.blender_versions, precalc_paths):
                    active_rules.append(rule)
                    
            if active_rules:
                project_name = getattr(bpy.data.project, "name", "")
                title = f"{project_name} Scripts" if project_name else "Project Scripts"
                if self.draw_scripts_box(layout, context, scripts_dir, active_rules, title):
                    has_valid_scripts = True
                    
        if not has_valid_scripts:
            layout.label(text="No active scripts found", icon='INFO')
            layout.label(text="for this file's context.")

class AUTOMATON_PT_view3d_panel(AUTOMATON_PT_panel_base, bpy.types.Panel):
    bl_idname = "AUTOMATON_PT_view3d_panel"
    bl_space_type = 'VIEW_3D'
    @classmethod
    def poll(cls, context):
        addon = context.preferences.addons.get(__package__)
        if addon:
            return addon.preferences.show_in_view3d
        return True

class AUTOMATON_PT_vse_panel(AUTOMATON_PT_panel_base, bpy.types.Panel):
    bl_idname = "AUTOMATON_PT_vse_panel"
    bl_space_type = 'SEQUENCE_EDITOR'
    @classmethod
    def poll(cls, context):
        addon = context.preferences.addons.get(__package__)
        if addon:
            return addon.preferences.show_in_vse
        return True

classes = (
    AUTOMATON_PT_view3d_panel,
    AUTOMATON_PT_vse_panel,
)