import bpy
import os
from . import core, properties

# ------------------------------------------------------------------------
#    UI Update Callbacks
# ------------------------------------------------------------------------

def defer_panel_update():
    addon = bpy.context.preferences.addons.get(__package__)
    if not addon: return None
    prefs = addon.preferences
    
    from . import panels
    
    try: bpy.utils.unregister_class(panels.AUTOMATON_PT_view3d_panel)
    except (RuntimeError, ValueError): pass
    try: bpy.utils.unregister_class(panels.AUTOMATON_PT_vse_panel)
    except (RuntimeError, ValueError): pass
    
    panels.AUTOMATON_PT_view3d_panel.bl_category = prefs.panel_tab_name
    panels.AUTOMATON_PT_vse_panel.bl_category = prefs.panel_tab_name
    
    try: bpy.utils.register_class(panels.AUTOMATON_PT_view3d_panel)
    except (RuntimeError, ValueError): pass
    try: bpy.utils.register_class(panels.AUTOMATON_PT_vse_panel)
    except (RuntimeError, ValueError): pass
    
    return None

def update_panel_category(self, context):
    if not bpy.app.timers.is_registered(defer_panel_update):
        bpy.app.timers.register(defer_panel_update, first_interval=0.01)

# ------------------------------------------------------------------------
#    UILists & Drawing Helpers
# ------------------------------------------------------------------------

class AUTOMATON_UL_rules(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)
        
        icon_status = 'CHECKBOX_HLT' if item.enabled else 'CHECKBOX_DEHLT'
        row.prop(item, "enabled", text="", icon=icon_status, emboss=False)
        
        info_row = row.row(align=True)
        info_row.enabled = item.enabled
        
        # Visually differenciate Directories vs Files in the List
        is_dir = False
        is_script = False
        tooltip_msg = ""
        
        if item.script_file and item.script_file != 'NONE':
            is_dir = item.script_file.endswith('/')
            if is_dir:
                if item.script_file == './':
                    script_name = "All Scripts"
                else:
                    script_name = item.script_file[:-1]
                icon_type = 'FILE_FOLDER'
                
                # Retrieve files for tooltip
                try:
                    scripts_dir = core.get_scripts_dir(data) # 'data' here is the AutomatonProject instance
                    if scripts_dir:
                        py_files, _ = core.get_cached_items(scripts_dir)
                        if item.script_file == './':
                            target_files = [f for f in py_files if '/' not in f]
                        else:
                            prefix = item.script_file
                            target_files = [os.path.basename(f) for f in py_files if f.startswith(prefix) and '/' not in f[len(prefix):]]
                            
                        if target_files:
                            if len(target_files) > 15:
                                display_files = target_files[:15]
                                display_files.append(f"... and {len(target_files) - 15} more")
                                tooltip_msg = "Targeted Scripts:\n• " + "\n• ".join(display_files)
                            else:
                                tooltip_msg = "Targeted Scripts:\n• " + "\n• ".join(target_files)
                        else:
                            tooltip_msg = "No scripts found in this directory."
                except (OSError, ValueError):
                    tooltip_msg = "Could not read directory contents."
                    
            else:
                is_script = True
                if '/' in item.script_file:
                    d, f = item.script_file.rsplit('/', 1)
                    script_name = f"{d} - {os.path.splitext(f)[0]}"
                else:
                    script_name = os.path.splitext(item.script_file)[0]
                icon_type = 'FILE_SCRIPT'
                tooltip_msg = f"Targeted Script:\n• {item.script_file}"
        else:
            script_name = "No Target Selected"
            icon_type = 'ERROR'
            
        # Draw the icon as the tooltip operator, and the text as a standard label so the row remains selectable
        if is_dir:
            op = info_row.operator("automaton.folder_tooltip", text="", icon=icon_type, emboss=False)
            op.message = tooltip_msg
            info_row.label(text=script_name)
        elif is_script:
            op = info_row.operator("automaton.script_tooltip", text="", icon=icon_type, emboss=False)
            op.message = tooltip_msg
            info_row.label(text=script_name)
        else:
            info_row.label(text=script_name, icon=icon_type)
        
        try:
            handler_label = item.bl_rna.properties['handler_type'].enum_items[item.handler_type].name
        except (AttributeError, TypeError, ValueError, KeyError):
            handler_label = item.handler_type
            
        handler_row = info_row.row(align=True)
        handler_row.alignment = 'RIGHT'
        
        if item.blender_versions:
            handler_row.operator("automaton.filter_icon", text="", icon='BLENDER', emboss=False).message = f"Blender Versions: {item.blender_versions}"
        if item.once_per_session:
            handler_row.operator("automaton.session_icon", text="", icon='TEMP', emboss=False).message = "Runs only once until Blender is restarted"
        if item.cooldown_hours > 0.0:
            cd = item.cooldown_hours
            hr_str = "hour" if cd == 1.0 else "hours"
            handler_row.operator("automaton.cooldown_icon", text="", icon='TIME', emboss=False).message = f"Every {cd:g} {hr_str}"
            
        filters_msg = []
        if item.dir_scope_include: filters_msg.append(f"Scope IN: {item.dir_scope_include}")
        if item.dir_scope_exclude: filters_msg.append(f"Scope EX: {item.dir_scope_exclude}")
        if item.file_filter: filters_msg.append(f"File IN: {item.file_filter}")
        if item.file_exclude: filters_msg.append(f"File EX: {item.file_exclude}")
            
        if filters_msg:
            handler_row.operator("automaton.filter_icon", text="", icon='FILTER', emboss=False).message = " | ".join(filters_msg)
        else:
            handler_row.operator("automaton.filter_icon", text="", icon='WORLD', emboss=False).message = "Runs Globally"
            
        handler_row.label(text=handler_label)


def draw_rule_details(layout, rule, project_idx):
    """Draws a clean property split form for the selected rule in the UIList"""
    box = layout.box()
    if not rule:
        return
        
    col = box.column()
    
    def draw_row(prop_name, label_text, icon_name, is_relative_path=False, show_clear=False, show_assign_version=False):
        split = col.split(factor=0.35)
        left = split.row()
        left.alignment = 'RIGHT'
        left.label(text=label_text)
            
        right = split.row(align=True)
        right.label(icon=icon_name)
        right.prop(rule, prop_name, text="")
        
        if show_assign_version:
            assign_op = right.operator("automaton.assign_current_version", icon='ADD', text="")
            assign_op.project_index = project_idx
        
        if is_relative_path:
            op = right.operator("automaton.pick_rule_path", icon='FILE_FOLDER', text="")
            op.prop_name = prop_name
            op.project_index = project_idx
            
        if show_clear:
            clear_op = right.operator("automaton.clear_string", icon='X', text="")
            clear_op.target = prop_name
            clear_op.project_index = project_idx
            clear_op.is_rule_prop = True
        
    draw_row("script_file", "Target", 'FILE_SCRIPT')
    draw_row("handler_type", "Trigger", 'PLAY')
    draw_row("blender_versions", "Blender Versions", 'BLENDER', show_clear=True, show_assign_version=True)
    draw_row("once_per_session", "Once Per Session", 'TEMP')
    draw_row("cooldown_hours", "Cooldown (Hours)", 'TIME')
    
    col.separator()
    draw_row("dir_scope_include", "Scope (Include)", 'FOLDER_REDIRECT', is_relative_path=True, show_clear=True)
    draw_row("dir_scope_exclude", "Scope (Exclude)", 'X', is_relative_path=True, show_clear=True)
    
    col.separator()
    draw_row("file_filter", "File Include", 'FILE_BLEND', show_clear=True)
    draw_row("file_exclude", "File Exclude", 'X', show_clear=True)

    if rule.script_file and rule.script_file != 'NONE':
        addon = bpy.context.preferences.addons.get(__package__)
        if addon:
            project = addon.preferences.projects[project_idx]
            scripts_dir = core.get_scripts_dir(project)
            if scripts_dir:
                col.separator()
                
                run_row = col.row()
                run_row.scale_y = 1.2
                
                btn_text = "Scan Project for Matches"
                op = run_row.operator("automaton.dry_run_rule", text=btn_text, icon='CONSOLE')
                op.project_index = project_idx
                op.rule_index = project.active_rule_index


# ------------------------------------------------------------------------
#    Add-on Preferences
# ------------------------------------------------------------------------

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
        default=True
    )
    show_in_vse: bpy.props.BoolProperty(
        name="Show in Sequence Editor",
        default=True
    )
    
    projects: bpy.props.CollectionProperty(type=properties.AutomatonProject)

    def draw(self, context):
        layout = self.layout
        
        self.draw_general_settings(layout)
        layout.separator()
        self.draw_project_configs(layout)

    def draw_general_settings(self, layout):
        box = layout.box()
        box.label(text="General Settings", icon='PREFERENCES')
        
        col = box.column()
        
        def draw_setting_row(prop_name, label_text, icon_name):
            split = col.split(factor=0.35)
            left = split.row()
            left.alignment = 'RIGHT'
            left.label(text=label_text)
            
            right = split.row(align=True)
            right.label(icon=icon_name)
            right.prop(self, prop_name, text="")

        draw_setting_row("panel_tab_name", "Tab Name", 'PROPERTIES')
        draw_setting_row("show_in_view3d", "Show in 3D Viewport", 'VIEW3D')
        draw_setting_row("show_in_vse", "Show in Sequence Editor", 'SEQUENCE')

    def draw_project_configs(self, layout):
        proj_col = layout.column(align=True)
        proj_col.label(text="Project Configurations:")
        
        row = layout.row()
        row.operator("automaton.add_project", text="Add New Project", icon='NEWFOLDER')
        
        if len(self.projects) == 0:
            empty_box = layout.box()
            empty_box.label(text="No projects configured. Click 'Add New Project' to begin.", icon='INFO')
            return
            
        for i, project in enumerate(self.projects):
            box = layout.box()
            row = box.row(align=True)
            row.prop(project, "expanded", icon='TRIA_DOWN' if project.expanded else 'TRIA_RIGHT', text="", emboss=False)
            row.prop(project, "name", text="")
            
            remove_op = row.operator("automaton.remove_project", text="", icon='X')
            remove_op.index = i
            
            if project.expanded:
                self.draw_single_project(box, project, i)

    def draw_single_project(self, box, project, project_idx):
        col = box.column()
        
        col.label(text="Project Paths", icon='FILE_FOLDER')
        
        path_box = col.box()
        path_col = path_box.column(align=True)
        
        # Consistent manual splitting to match Rule Details width
        def draw_path_row(prop_name, label_text, icon_name, target_op):
            split = path_col.split(factor=0.35)
            left = split.row()
            left.alignment = 'RIGHT'
            left.label(text=label_text)
            
            right = split.row(align=True)
            right.label(icon=icon_name)
            right.prop(project, prop_name, text="")
            
            pick_op = right.operator(target_op, icon='FILE_FOLDER', text="")
            pick_op.target = prop_name
            pick_op.project_index = project_idx
            
            clear_op = right.operator("automaton.clear_string", icon='X', text="")
            clear_op.target = prop_name
            clear_op.project_index = project_idx
            clear_op.is_rule_prop = False

        draw_path_row("project_root", "Project Root", 'FILE_FOLDER', "automaton.pick_absolute_path")
        draw_path_row("scripts_rel_path", "Scripts Sub-path", 'FILE_FOLDER', "automaton.pick_path")
        
        scripts_dir = core.get_scripts_dir(project)
        if not scripts_dir or not os.path.isdir(scripts_dir):
            err_box = path_col.box()
            err_box.alert = True
            err_box.label(text="Invalid Project Root or Scripts Sub-path.", icon='ERROR')
            return
            
        resolved_label = path_col.row()
        resolved_label.active = False
        resolved_label.alignment = 'RIGHT'
        resolved_label.label(text=f"Resolved: {scripts_dir}")
            
        col.separator()
        
        t_col = col.column()
        t_col.label(text="Rules List:", icon='TIME')
        
        list_row = t_col.row()
        list_row.template_list("AUTOMATON_UL_rules", "", project, "rules", project, "active_rule_index", rows=8)
        
        ctrl_col = list_row.column(align=True)
        add_rule_op = ctrl_col.operator("automaton.add_rule", text="", icon='ADD')
        add_rule_op.project_index = project_idx
        
        dup_rule_op = ctrl_col.operator("automaton.duplicate_rule", text="", icon='COPYDOWN')
        dup_rule_op.project_index = project_idx
        
        rm_rule_op = ctrl_col.operator("automaton.remove_rule", text="", icon='REMOVE')
        rm_rule_op.project_index = project_idx
        
        ctrl_col.separator()
        up_op = ctrl_col.operator("automaton.move_rule", text="", icon='TRIA_UP')
        up_op.project_index = project_idx
        up_op.direction = 'UP'
        
        down_op = ctrl_col.operator("automaton.move_rule", text="", icon='TRIA_DOWN')
        down_op.project_index = project_idx
        down_op.direction = 'DOWN'

        if len(project.rules) > 0 and project.active_rule_index < len(project.rules):
            draw_rule_details(t_col, project.rules[project.active_rule_index], project_idx)

classes = (
    AUTOMATON_UL_rules,
    AutomatonPreferences,
)