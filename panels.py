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

    def draw_scripts_box(self, layout, context, scripts_dir, rules, title):
        py_files = [f for f in os.listdir(scripts_dir) if f.endswith('.py')]
        if not py_files:
            return False
            
        valid_scripts = {}
        for py_file in py_files:
            script_rules = [r for r in rules if r.script_file == py_file]
            if script_rules:
                valid_scripts[py_file] = script_rules

        if not valid_scripts:
            return False
            
        # Clean folder header
        header_row = layout.row()
        header_row.label(text=title, icon='FILE_FOLDER')
        
        col = layout.column()
        scene = context.scene
        disabled_local = [d.trigger_id for d in scene.automaton_disabled_triggers]

        for py_file in sorted(valid_scripts.keys()):
            script_col = col.column(align=True)
            
            full_path = os.path.join(scripts_dir, py_file)
            display_name = os.path.splitext(py_file)[0]
            
            # Big playable script button
            btn_row = script_col.row(align=True)
            btn_row.scale_y = 1.2
            op = btn_row.operator("automaton.run_script", text=display_name, icon='PLAY')
            op.filepath = full_path
            
            active_triggers = [r for r in valid_scripts[py_file] if getattr(r, 'enabled', True)]
            if active_triggers:
                # Sub-list of triggers cleanly indented below the script
                for r in active_triggers:
                    trigger_id = f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}"
                    is_disabled = trigger_id in disabled_local
                    try:
                        trigger_name = r.bl_rna.properties['handler_type'].enum_items[r.handler_type].name
                    except (KeyError, AttributeError):
                        trigger_name = r.handler_type
                        
                    trig_row = script_col.row(align=True)
                    
                    # Create an indent
                    trig_row.separator(factor=2.0)
                    
                    icon = 'CHECKBOX_DEHLT' if is_disabled else 'CHECKBOX_HLT'
                    toggle_op = trig_row.operator("automaton.toggle_local_trigger", text="", icon=icon, emboss=False)
                    toggle_op.trigger_id = trigger_id
                    
                    info_row = trig_row.row(align=True)
                    info_row.enabled = not is_disabled
                    
                    # Optional Icons (Cooldown)
                    if getattr(r, 'cooldown_hours', 0.0) > 0.0:
                        cd = getattr(r, 'cooldown_hours', 0.0)
                        hr_str = "h" if cd == 1.0 else "h"
                        info_row.operator("automaton.cooldown_icon", text="", icon='TIME', emboss=False).message = f"Every {cd:g}{hr_str}"
                        
                    info_row.label(text=trigger_name)
                    
            # A little space before the next script
            col.separator(factor=0.5)
            
        layout.separator()
        return True

    def draw(self, context):
        layout = self.layout
        addon = context.preferences.addons.get(__package__)
        if not addon: return
        prefs = addon.preferences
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
        
        for folder in prefs.folders:
            is_current_project = False
            if folder.project_root and abs_blend_path:
                abs_project_root = os.path.normcase(os.path.abspath(bpy.path.abspath(folder.project_root)))
                if not abs_project_root.endswith(os.sep): abs_project_root += os.sep
                if abs_blend_path.startswith(abs_project_root):
                    is_current_project = True
                
            scripts_dir = core.get_scripts_dir(folder)
            if scripts_dir and os.path.isdir(scripts_dir):
                active_rules = []
                added_ids = set()
                disabled_ids = []
                
                if is_current_project:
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
                        disabled_ids.extend([d.rule_id for d in best_sp.disabled_project_rules])
                        for r in folder.rules:
                            r_id = f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}"
                            if r_id not in disabled_ids:
                                active_rules.append(r)
                                added_ids.add(r_id)
                        for r in best_sp.rules:
                            r_id = f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}"
                            if r_id not in added_ids:
                                active_rules.append(r)
                                added_ids.add(r_id)
                    else:
                        for r in folder.rules:
                            r_id = f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}"
                            active_rules.append(r)
                            added_ids.add(r_id)

                # Add rules specifically configured to run globally
                for r in folder.rules:
                    if getattr(r, "run_globally", False):
                        r_id = f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}"
                        if r_id not in added_ids and r_id not in disabled_ids:
                            active_rules.append(r)
                            added_ids.add(r_id)
                for sp in folder.subpaths:
                    for r in sp.rules:
                        if getattr(r, "run_globally", False):
                            r_id = f"{r.script_file}:{r.handler_type}:{getattr(r, 'file_filter', '')}:{getattr(r, 'file_exclude', '')}"
                            if r_id not in added_ids:
                                active_rules.append(r)
                                added_ids.add(r_id)
                
                if active_rules:
                    title = folder.name if folder.name else (os.path.basename(scripts_dir) or scripts_dir)
                    if not is_current_project:
                        title += " (Global)"
                    if self.draw_scripts_box(layout, context, scripts_dir, active_rules, title):
                        has_valid_scripts = True
                    
        if prefs.general_scripts_path:
            scripts_dir = bpy.path.abspath(prefs.general_scripts_path)
            if scripts_dir and os.path.isdir(scripts_dir):
                valid_general_rules = []
                for r in prefs.general_rules:
                    if matched_project and not r.run_in_projects:
                        continue
                    valid_general_rules.append(r)
                    
                if valid_general_rules:
                    if self.draw_scripts_box(layout, context, scripts_dir, valid_general_rules, "Global"):
                        has_valid_scripts = True

        if len(prefs.folders) == 0 and not prefs.general_scripts_path:
            layout.label(text="No configuration added.", icon='ERROR')
            layout.operator("preferences.addon_show", text="Open Preferences", icon='PREFERENCES').module = __package__
            return
            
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