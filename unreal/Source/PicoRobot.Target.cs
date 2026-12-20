using UnrealBuildTool;
public class PicoRobotTarget : TargetRules
{
    public PicoRobotTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("PicoRobot");
    }
}
