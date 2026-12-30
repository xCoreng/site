#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TurretRig.generated.h"

/** Hull, turret, barrel and muzzle. The actor itself is the hull. */
UCLASS()
class MATRIXLAB_API ATurretRig : public AActor
{
	GENERATED_BODY()

public:
	ATurretRig();
	virtual void Tick(float DeltaSeconds) override;

	/** Turns the turret and the barrel so that the muzzle axis passes through WorldTarget. */
	UFUNCTION(BlueprintCallable, Category = "Turret")
	void AimAt(const FVector& WorldTarget);

	/** Muzzle position computed by hand: child * parent, up to the world. */
	FVector MuzzleByMatrix() const;

	/** Distance from a point to the barrel axis, ahead of the muzzle only. */
	double MissDistance(const FVector& WorldTarget) const;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Turret")
	TObjectPtr<AActor> Target;

	UPROPERTY(VisibleAnywhere, Category = "Turret")
	TObjectPtr<USceneComponent> Hull;

	UPROPERTY(VisibleAnywhere, Category = "Turret")
	TObjectPtr<USceneComponent> Turret;

	UPROPERTY(VisibleAnywhere, Category = "Turret")
	TObjectPtr<USceneComponent> Barrel;

	UPROPERTY(VisibleAnywhere, Category = "Turret")
	TObjectPtr<USceneComponent> Muzzle;
};
