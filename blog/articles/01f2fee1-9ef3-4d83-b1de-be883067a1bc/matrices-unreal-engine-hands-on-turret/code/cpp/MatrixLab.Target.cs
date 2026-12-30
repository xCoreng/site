using UnrealBuildTool;

public class MatrixLabTarget : TargetRules
{
	public MatrixLabTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("MatrixLab");
	}
}
