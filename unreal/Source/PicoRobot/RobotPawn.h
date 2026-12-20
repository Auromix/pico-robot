#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "RobotPawn.generated.h"

class UCameraComponent;
class UMotionControllerComponent;
class UInputAction;
struct FRobotStage;

UCLASS()
class ARobotPawn : public APawn
{
    GENERATED_BODY()
  public:
    ARobotPawn();
    virtual void BeginPlay() override;
    virtual void Tick(float Delta) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void SetupPlayerInputComponent(UInputComponent* Input) override;

  private:
    UPROPERTY() TObjectPtr<UCameraComponent> Camera;
    UPROPERTY() TObjectPtr<USceneComponent> Anchor;
    UPROPERTY() TArray<TObjectPtr<UMotionControllerComponent>> Wands;
    UPROPERTY() TArray<TObjectPtr<UInputAction>> Actions;
    TSharedPtr<FRobotStage> Stage;
    void Suspend();
};
