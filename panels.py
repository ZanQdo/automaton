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

    def draw_scripts_box(self, layout, context, scripts_dir, active_rules, title):
        py_files = [f for f in os.listdir(scripts_dir) if f.endswith('.py')]
        if not py_files:
            return False
            
        valid_scripts = {}
        for py_file in py_files:
            script_rules = [r for r in active_rules if r.script_file == py_file]
            if script_rules:
                valid_scripts[py_file] = script_rules

        if not valid_scripts:
            return False
            
        header_row = layout.row()
        header_row.label(text=title, icon='FILE_SCRIPT')
        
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
            
            trigger_list = [r for r in valid_scripts[py_file] if getattr(r, 'enabled', True)]
            if trigger_list:
                for r in trigger_list:
                    trigger_id = core.get_rule_id(r)
                    is_disabled = trigger_id in disabled_local
                    
                    try:
                        trigger_name = r.bl_rna.properties['handler_type'].enum_items[r.handler_type].name
                    except (KeyError, AttributeError):
                        trigger_name = r.handler_type
                        
                    trig_row = script_col.row(align=True)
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
                    
            col.separator(factor=0.5)
            
        layout.separator()
        return True

    def draw(self, context):
        layout = self.layout
        addon = context.preferences.addons.get(__package__)
        if not addon: return
        prefs = addon.preferences
        
        if len(prefs.folders) == 0:
            layout.label(text="No projects configured.", icon='ERROR')
            layout.operator("preferences.addon_show", text="Open Preferences", icon='PREFERENCES').module = __package__
            return

        current_file = bpy.data.filepath
        has_valid_scripts = False
        
        for folder in prefs.folders:
            scripts_dir = core.get_scripts_dir(folder)
            if not scripts_dir or not os.path.isdir(scripts_dir):
                continue
                
            active_rules = []
            for rule in folder.rules:
                if core.check_rule_conditions(folder, current_file, rule.file_filter, rule.file_exclude, rule.dir_scope_include, rule.dir_scope_exclude):
                    active_rules.append(rule)
                    
            if active_rules:
                title = folder.name if folder.name else "Project Scripts"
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