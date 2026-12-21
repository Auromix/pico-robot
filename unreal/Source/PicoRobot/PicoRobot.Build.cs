using System.IO;
using UnrealBuildTool;

public class PicoRobot : ModuleRules
{
    public PicoRobot(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[] {
            "Core", "CoreUObject", "Engine", "InputCore", "HeadMountedDisplay", "XRBase",
            "EnhancedInput", "ProceduralMeshComponent", "RHI", "RenderCore"
        });
        PrivateIncludePaths.Add(Path.GetFullPath(Path.Combine(ModuleDirectory, "../../../core/include")));
        PrivateDependencyModuleNames.AddRange(new string[] { "PicoBody" });
        string platform = target.Platform.ToString();
        string physics = Path.GetFullPath(Path.Combine(ModuleDirectory, "../../../build/physics", platform));
        PublicSystemIncludePaths.Add(Path.Combine(physics, "include"));
        if (target.Platform == UnrealTargetPlatform.Mac)
        {
            PrivateDependencyModuleNames.AddRange(new string[] { "ApplicationCore", "SlateCore" });
            string path = Path.Combine(physics, "libmujoco.dylib");
            PublicAdditionalLibraries.Add(path);
            RuntimeDependencies.Add("$(BinaryOutputDir)/libmujoco.dylib", path);
        }
        if (target.Platform == UnrealTargetPlatform.Android)
        {
            PrivateDependencyModuleNames.AddRange(new string[] { "Launch", "ApplicationCore" });
            PublicAdditionalLibraries.Add(Path.Combine(physics, "libmujoco.so"));
            AdditionalPropertiesForReceipt.Add("AndroidPlugin",Path.Combine(ModuleDirectory, "PicoRobot_APL.xml"));
        }
    }
}
