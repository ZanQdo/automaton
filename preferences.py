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
    except: pass
    try: bpy.utils.unregister_class(panels.AUTOMATON_PT_vse_panel)
    except: pass
    
    panels.AUTOMATON_PT_view3d_panel.bl_category = prefs.panel_tab_name
    panels.AUTOMATON_PT_vse_panel.bl_category = prefs.panel_tab_name
    
    try: bpy.utils.register_class(panels.AUTOMATON_PT_view3d_panel)
    except: pass
    try: bpy.utils.register_class(panels.AUTOMATON_PT_vse_panel)
    except: pass
    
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
        
        script_name = os.path.splitext(item.script_file)[0] if item.script_file and item.script_file != 'NONE' else "No Script Selected"
        info_row.label(text=script_name, icon='TEXT')
        
        try:
            handler_label = item.bl_rna.properties['handler_type'].enum_items[item.handler_type].name
        except:
            handler_label = item.handler_type
            
        handler_row = info_row.row(align=True)
        handler_row.alignment = 'RIGHT'
        
        if getattr(item, 'cooldown_hours', 0.0) > 0.0:
            cd = item.cooldown_hours
            hr_str = "hour" if cd == 1.0 else "hours"
            handler_row.operator("automaton.cooldown_icon", text="", icon='TIME', emboss=False).message = f"Every {cd:g} {hr_str}"
            
        filters_msg = []
        if getattr(item, 'dir_scope_include', ""): filters_msg.append(f"Scope IN: {item.dir_scope_include}")
        if getattr(item, 'dir_scope_exclude', ""): filters_msg.append(f"Scope EX: {item.dir_scope_exclude}")
        if getattr(item, 'file_filter', ""): filters_msg.append(f"File IN: {item.file_filter}")
        if getattr(item, 'file_exclude', ""): filters_msg.append(f"File EX: {item.file_exclude}")
            
        if filters_msg:
            handler_row.operator("automaton.filter_icon", text="", icon='FILTER', emboss=False).message = " | ".join(filters_msg)
        else:
            handler_row.operator("automaton.filter_icon", text="", icon='WORLD', emboss=False).message = "Runs Globally"
            
        handler_row.label(text=handler_label)


def draw_rule_details(layout, rule, folder_idx):
    """Draws a clean property split form for the selected rule in the UIList"""
    box = layout.box()
    if not rule:
        return
        
    col = box.column()
    
    def draw_row(prop_name, label_text, icon_name, is_relative_path=False, show_clear=False):
        split = col.split(factor=0.35)
        left = split.row()
        left.alignment = 'RIGHT'
        left.label(text=label_text)
        right = split.row(align=True)
        right.label(icon=icon_name)
        right.prop(rule, prop_name, text="")
        
        if is_relative_path:
            op = right.operator("automaton.pick_rule_path", icon='FILE_FOLDER', text="")
            op.prop_name = prop_name
            op.folder_index = folder_idx
            
        if show_clear:
            clear_op = right.operator("automaton.clear_string", icon='X', text="")
            clear_op.target = prop_name
            clear_op.folder_index = folder_idx
            clear_op.is_rule_prop = True
        
    draw_row("script_file", "Script", 'TEXT')
    draw_row("handler_type", "Trigger", 'PLAY')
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
            folder = addon.preferences.folders[folder_idx]
            scripts_dir = core.get_scripts_dir(folder)
            if scripts_dir:
                col.separator()
                
                is_global = not bool(rule.dir_scope_include.strip())
                if is_global:
                    col.label(text="Global Rule: Dry run will only scan Project Root.", icon='INFO')
                
                run_row = col.row()
                run_row.scale_y = 1.2
                
                btn_text = "Dry Run (Project Root Only)" if is_global else "Dry Run Target List"
                op = run_row.operator("automaton.dry_run_rule", text=btn_text, icon='CONSOLE')
                op.folder_index = folder_idx
                op.rule_index = folder.active_rule_index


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
    show_help: bpy.props.BoolProperty(
        name="Show Help",
        default=False
    )
    
    folders: bpy.props.CollectionProperty(type=properties.AutomatonFolder)

    def draw(self, context):
        layout = self.layout
        
        self.draw_general_settings(layout)
        layout.separator()
        self.draw_help(layout)
        layout.separator()
        self.draw_project_configs(layout)

    def draw_general_settings(self, layout):
        box = layout.box()
        box.label(text="General Settings", icon='PREFERENCES')
        
        col = box.column()
        col.use_property_split = True
        col.use_property_decorate = False
        
        col.prop(self, "panel_tab_name")
        col.prop(self, "show_in_view3d")
        col.prop(self, "show_in_vse")

    def draw_help(self, layout):
        box = layout.box()
        row = box.row(align=True)
        row.prop(self, "show_help", icon='TRIA_DOWN' if self.show_help else 'TRIA_RIGHT', text="", emboss=False)
        row.label(text="Help: Wildcards & Filtering", icon='HELP')

        if self.show_help:
            col = box.column(align=False)
            col.label(text="Paths and file names are matched using standard wildcards:")
            
            # Syntax box
            syntax_box = col.box()
            syntax_box.label(text="Syntax:", icon='TEXT')
            syntax_box.label(text="  * = Matches everything (e.g., '*_rig.blend' matches 'char_rig.blend')")
            syntax_box.label(text="  ?  = Matches any single character (e.g., 'shot_0?.blend' matches 'shot_01.blend')")
            syntax_box.label(text="  // = Starts match strictly from Project Root (e.g., '//assets/' only matches the root assets folder)")
            
            # Auto-wildcards box
            auto_box = col.box()
            auto_box.label(text="Auto-Wildcards (Smart Matching):", icon='LIGHT')
            auto_box.label(text="If no explicit wildcards (*, ?) are used, they are added automatically:")
            auto_box.label(text="  • 'chars'  becomes  '*chars*'")
            auto_box.label(text="  • '//assets'  becomes  '//assets/*'")
            
            # Multiples box
            multi_box = col.box()
            multi_box.label(text="Multiple Filters:", icon='LINENUMBERS_ON')
            multi_box.label(text="Separate multiple conditions with commas. (e.g., 'rig, proxy, //assets')")

    def draw_project_configs(self, layout):
        proj_col = layout.column(align=True)
        proj_col.label(text="Project Configurations:")
        proj_col.label(text="Set up separate flat-list rules for multiple project roots.", icon='INFO')
        
        row = layout.row()
        row.operator("automaton.add_folder", text="Add New Project", icon='NEWFOLDER')
        
        if len(self.folders) == 0:
            empty_box = layout.box()
            empty_box.label(text="No projects configured. Click 'Add New Project' to begin.", icon='INFO')
            return
            
        for i, folder in enumerate(self.folders):
            box = layout.box()
            row = box.row(align=True)
            row.prop(folder, "expanded", icon='TRIA_DOWN' if folder.expanded else 'TRIA_RIGHT', text="", emboss=False)
            row.prop(folder, "name", text="")
            
            remove_op = row.operator("automaton.remove_folder", text="", icon='X')
            remove_op.index = i
            
            if folder.expanded:
                self.draw_single_project(box, folder, i)

    def draw_single_project(self, box, folder, folder_idx):
        col = box.column()
        
        col.label(text="Project Paths", icon='FILE_FOLDER')
        
        path_box = col.box()
        path_col = path_box.column(align=True)
        path_col.use_property_split = True
        path_col.use_property_decorate = False
        
        root_row = path_col.row(align=True)
        root_row.prop(folder, "project_root", text="Project Root")
        
        pick_root_op = root_row.operator("automaton.pick_absolute_path", icon='FILE_FOLDER', text="")
        pick_root_op.target = "project_root"
        pick_root_op.folder_index = folder_idx
        
        clear_root_op = root_row.operator("automaton.clear_string", icon='X', text="")
        clear_root_op.target = "project_root"
        clear_root_op.folder_index = folder_idx
        
        script_row = path_col.row(align=True)
        script_row.prop(folder, "scripts_rel_path", text="Scripts Sub-path")
        
        pick_op = script_row.operator("automaton.pick_path", icon='FILE_FOLDER', text="")
        pick_op.target = "scripts_rel_path"
        pick_op.folder_index = folder_idx
        
        clear_path_op = script_row.operator("automaton.clear_string", icon='X', text="")
        clear_path_op.target = "scripts_rel_path"
        clear_path_op.folder_index = folder_idx
        
        scripts_dir = core.get_scripts_dir(folder)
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
        list_row.template_list("AUTOMATON_UL_rules", "", folder, "rules", folder, "active_rule_index", rows=5)
        
        ctrl_col = list_row.column(align=True)
        add_rule_op = ctrl_col.operator("automaton.add_rule", text="", icon='ADD')
        add_rule_op.folder_index = folder_idx
        
        rm_rule_op = ctrl_col.operator("automaton.remove_rule", text="", icon='REMOVE')
        rm_rule_op.folder_index = folder_idx
        
        ctrl_col.separator()
        up_op = ctrl_col.operator("automaton.move_rule", text="", icon='TRIA_UP')
        up_op.folder_index = folder_idx
        up_op.direction = 'UP'
        
        down_op = ctrl_col.operator("automaton.move_rule", text="", icon='TRIA_DOWN')
        down_op.folder_index = folder_idx
        down_op.direction = 'DOWN'

        if len(folder.rules) > 0 and folder.active_rule_index < len(folder.rules):
            draw_rule_details(t_col, folder.rules[folder.active_rule_index], folder_idx)

classes = (
    AUTOMATON_UL_rules,
    AutomatonPreferences,
)