#include "PreviewPointer.h"

#if PLATFORM_MAC && !WITH_EDITOR
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "GameFramework/PlayerController.h"
#include "GenericPlatform/GenericWindow.h"
#include "Mac/CocoaThread.h"
#include "Misc/ScopeLock.h"
#include "Widgets/SWindow.h"

void FPreviewPointer::Open(APlayerController& Player) {
    auto* User = Player.GetLocalPlayer();
    if (Observer || !User || !User->ViewportClient)
        return;
    auto GameWindow = User->ViewportClient->GetWindow();
    if (!GameWindow.IsValid())
        return;
    auto Native = GameWindow->GetNativeWindow();
    if (!Native.IsValid())
        return;
    void* Handle = Native->GetOSWindowHandle();
    if (!Handle)
        return;

    // Local to this app and this window. Leave all events in the normal
    // responder chain. Window points are independent of the Retina scale.
    MainThreadCall(^{
      NSEventMask Mask = NSEventMaskMouseMoved | NSEventMaskLeftMouseDown |
                         NSEventMaskLeftMouseDragged | NSEventMaskLeftMouseUp;
      auto HandlePointer = ^NSEvent*(NSEvent* Event) {
        if ((__bridge void*)Event.window != Handle)
            return Event;
        NSView* View = Event.window.contentView;
        NSRect Bounds = View.bounds;
        NSPoint P = [View convertPoint:Event.locationInWindow fromView:nil];
        if (Bounds.size.width <= 0 || Bounds.size.height <= 0)
            return Event;
        double U = (P.x - NSMinX(Bounds)) / NSWidth(Bounds);
        double V = (P.y - NSMinY(Bounds)) / NSHeight(Bounds);
        FScopeLock Lock(&this->Mutex);
        this->Point = FVector2D(U, View.isFlipped ? V : 1.0 - V);
        this->bSample = NSPointInRect(P, Bounds);
        if (!this->bSample) {
            this->bHeld = this->bPending = false;
            return Event;
        }
        if (Event.type == NSEventTypeLeftMouseDown) {
            this->bHeld = true;
            this->bPending = true;
            this->Press = this->Point;
        } else if (Event.type == NSEventTypeLeftMouseUp || Event.type == NSEventTypeMouseMoved) {
            this->bHeld = false;
        }
        return Event;
      };
      this->Observer = (__bridge void*)[NSEvent addLocalMonitorForEventsMatchingMask:Mask
                                                                             handler:HandlePointer];
    });
}

FPreviewPointer::~FPreviewPointer() {
    if (Observer)
        MainThreadCall(^{
          [NSEvent removeMonitor:(__bridge id)this->Observer];
        });
}

void FPreviewPointer::Reset() {
    FScopeLock Lock(&Mutex);
    bSample = bHeld = bPending = false;
}

bool FPreviewPointer::Read(APlayerController& Player, FVector& Position, FVector& Direction,
                           bool& Down) {
    // The viewport may still lack its native window during BeginPlay.
    // Retry until it exists, then register only once.
    if (!Observer)
        Open(Player);
    FVector2D Aim;
    {
        FScopeLock Lock(&Mutex);
        if (!bPending && !bSample)
            return false;
        Aim = bPending ? Press : Point;
        Down = bPending || bHeld;
        bPending = false;
    }
    int32 Width = 0, Height = 0;
    Player.GetViewportSize(Width, Height);
    return Width > 0 && Height > 0 &&
           Player.DeprojectScreenPositionToWorld(Aim.X * Width, Aim.Y * Height, Position,
                                                 Direction);
}
#endif
