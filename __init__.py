import bpy
import os

# ------------------------------------------------------------------------
#    Add-on Preferences
# ------------------------------------------------------------------------

class AutomatonPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    scripts_directory: bpy.props.StringProperty(
        name="Scripts Folder",
        description="Choose the folder containing your automation Python scripts",
        default="",
        subtype='DIR_PATH'
    )

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "scripts_directory")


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
        
        # Execute the python script in the current global namespace context
        try:
            with open(self.filepath, 'r', encoding='utf-8') as file:
                exec(compile(file.read(), self.filepath, 'exec'), globals())
            self.report({'INFO'}, f"Successfully ran: {os.path.basename(self.filepath)}")
        except Exception as e:
            self.report({'ERROR'}, f"Failed to run script: {e}")
            print(f"Error running {self.filepath}: {e}")
            
        return {'FINISHED'}


# ------------------------------------------------------------------------
#    Panels
# ------------------------------------------------------------------------

class AUTOMATON_PT_main_panel(bpy.types.Panel):
    """Creates a Panel in the Object properties window"""
    bl_label = "Automaton Scripts"
    bl_idname = "AUTOMATON_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Automaton'

    def draw(self, context):
        layout = self.layout
        prefs = context.preferences.addons[__package__].preferences
        
        scripts_dir = bpy.path.abspath(prefs.scripts_directory)
        
        if not scripts_dir or not os.path.isdir(scripts_dir):
            layout.label(text="Please set a valid script folder in Preferences.", icon='ERROR')
            layout.operator("preferences.addon_show", text="Open Preferences").module = __package__
            return

        # Scan the directory for python files
        py_files = [f for f in os.listdir(scripts_dir) if f.endswith('.py')]
        
        if not py_files:
            layout.label(text="No python scripts found in the folder.")
            return

        layout.label(text="Available Scripts:")
        
        col = layout.column(align=True)
        for py_file in sorted(py_files):
            full_path = os.path.join(scripts_dir, py_file)
            # Create a button for each script, removing the .py extension for the display name
            display_name = os.path.splitext(py_file)[0]
            op = col.operator(AUTOMATON_OT_run_script.bl_idname, text=display_name, icon='FILE_SCRIPT')
            op.filepath = full_path


# ------------------------------------------------------------------------
#    Registration
# ------------------------------------------------------------------------

classes = (
    AutomatonPreferences,
    AUTOMATON_OT_run_script,
    AUTOMATON_PT_main_panel,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

if __name__ == "__main__":
    register()