using UnrealBuildTool;
public class PicoRobotEditorTarget : TargetRules
{
    public PicoRobotEditorTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("PicoRobot");
    }
}
