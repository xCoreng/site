#include "TurretRig.h"
#include "Components/SceneComponent.h"

ATurretRig::ATurretRig()
{
	PrimaryActorTick.bCanEverTick = true;

	Hull = CreateDefaultSubobject<USceneComponent>(TEXT("Hull"));
	RootComponent = Hull;

	Turret = CreateDefaultSubobject<USceneComponent>(TEXT("Turret"));
	Turret->SetupAttachment(Hull);
	Turret->SetRelativeLocation(FVector(0.0, 0.0, 120.0));

	Barrel = CreateDefaultSubobject<USceneComponent>(TEXT("Barrel"));
	Barrel->SetupAttachment(Turret);
	Barrel->SetRelativeLocation(FVector(80.0, 0.0, 20.0));

	Muzzle = CreateDefaultSubobject<USceneComponent>(TEXT("Muzzle"));
	Muzzle->SetupAttachment(Barrel);
	Muzzle->SetRelativeLocation(FVector(200.0, 0.0, 0.0));
}

void ATurretRig::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Target)
	{
		AimAt(Target->GetActorLocation());
	}
}

void ATurretRig::AimAt(const FVector& WorldTarget)
{
	// Turret pivot before its own yaw, in the world: child * parent.
	const FMatrix PivotToWorld =
		FTranslationMatrix(Turret->GetRelativeLocation()) *
		Hull->GetComponentTransform().ToMatrixWithScale();

	// The inverse brings the target into the turret's space.
	const FVector Local = PivotToWorld.InverseTransformPosition(WorldTarget);

	const FVector Pivot = Barrel->GetRelativeLocation();            // (80, 0, 20)
	const double Yaw = FMath::RadiansToDegrees(FMath::Atan2(Local.Y, Local.X));
	const double Horizontal = FMath::Sqrt(Local.X * Local.X + Local.Y * Local.Y);
	const double Pitch = FMath::RadiansToDegrees(
		FMath::Atan2(Local.Z - Pivot.Z, Horizontal - Pivot.X));

	Turret->SetRelativeRotation(FRotator(0.0, Yaw, 0.0));           // pitch, yaw, roll
	Barrel->SetRelativeRotation(FRotator(Pitch, 0.0, 0.0));
}

FVector ATurretRig::MuzzleByMatrix() const
{
	const FMatrix BarrelToWorld =
		Barrel->GetRelativeTransform().ToMatrixWithScale() *
		Turret->GetRelativeTransform().ToMatrixWithScale() *
		Hull->GetComponentTransform().ToMatrixWithScale();
	return BarrelToWorld.TransformPosition(Muzzle->GetRelativeLocation());
}

double ATurretRig::MissDistance(const FVector& WorldTarget) const
{
	const FVector From = Barrel->GetComponentLocation();
	const FVector Axis = (Muzzle->GetComponentLocation() - From).GetSafeNormal();
	const FVector ToTarget = WorldTarget - From;
	const double Along = FVector::DotProduct(ToTarget, Axis);
	if (Along < FVector::Dist(From, Muzzle->GetComponentLocation()))
	{
		return TNumericLimits<double>::Max();   // behind the muzzle: not a hit
	}
	return (ToTarget - Axis * Along).Size();
}
