using UnrealBuildTool;

public class MatrixLabEditorTarget : TargetRules
{
	public MatrixLabEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("MatrixLab");
	}
}
