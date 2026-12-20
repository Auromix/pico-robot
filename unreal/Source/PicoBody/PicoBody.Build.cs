using UnrealBuildTool;
public class PicoBody : ModuleRules
{
    public PicoBody(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.Add("Core");
        PrivateDependencyModuleNames.AddRange(new string[] {
            "CoreUObject", "Engine", "InputCore", "HeadMountedDisplay", "XRBase",
            "OpenXRHMD", "AugmentedReality", "InputDevice", "ApplicationCore"
        });
        AddEngineThirdPartyPrivateStaticDependencies(target, "OpenXR");
    }
}
