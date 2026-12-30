#include "Misc/AutomationTest.h"
#include "Engine/World.h"
#include "Engine/Engine.h"
#include "TurretRig.h"

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FTurretRigTest, "XCoreng.Matrices.TurretRig",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FTurretRigTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false);
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);

	ATurretRig* Rig = World->SpawnActor<ATurretRig>();
	Rig->SetActorLocationAndRotation(FVector(1000, 500, 0), FRotator(0, 90, 0));
	Rig->Turret->SetRelativeRotation(FRotator(0, -30, 0));
	Rig->Barrel->SetRelativeRotation(FRotator(10, 0, 0));

	const FVector ByMatrix = Rig->MuzzleByMatrix();
	const FVector ByEngine = Rig->Muzzle->GetComponentLocation();
	AddInfo(FString::Printf(TEXT("muzzle matrix  (%.4f, %.4f, %.4f)"), ByMatrix.X, ByMatrix.Y, ByMatrix.Z));
	AddInfo(FString::Printf(TEXT("muzzle engine  (%.4f, %.4f, %.4f)"), ByEngine.X, ByEngine.Y, ByEngine.Z));
	TestTrue(TEXT("matrix chain matches the component hierarchy"), ByMatrix.Equals(ByEngine, 1e-6));

	const FVector Goal(400, 1800, 450);
	Rig->AimAt(Goal);
	const FRotator Yaw = Rig->Turret->GetRelativeRotation();
	const FRotator Pitch = Rig->Barrel->GetRelativeRotation();
	AddInfo(FString::Printf(TEXT("yaw %.6f  pitch %.6f"), Yaw.Yaw, Pitch.Pitch));
	AddInfo(FString::Printf(TEXT("miss %.9f cm"), Rig->MissDistance(Goal)));
	TestTrue(TEXT("barrel line passes through the target"), Rig->MissDistance(Goal) < 0.01);

	double Worst = 0.0;
	for (int32 Step = 0; Step <= 360; ++Step)
	{
		const double A = FMath::DegreesToRadians(double(Step));
		Rig->SetActorLocationAndRotation(
			FVector(1000 + 600 * FMath::Cos(A), 500 + 600 * FMath::Sin(A), 0),
			FRotator(0, Step + 90, 0));
		Rig->AimAt(Goal);
		Worst = FMath::Max(Worst, Rig->MissDistance(Goal));
	}
	AddInfo(FString::Printf(TEXT("worst miss over 361 poses %.9f cm"), Worst));
	TestTrue(TEXT("stays on target while driving"), Worst < 0.01);

	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
