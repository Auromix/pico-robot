#include "RobotGameMode.h"
#include "RobotPawn.h"

ARobotGameMode::ARobotGameMode()
{
    DefaultPawnClass = ARobotPawn::StaticClass();
    HUDClass = nullptr;
}
