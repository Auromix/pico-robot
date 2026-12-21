#pragma once
#include "CoreMinimal.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"
#include "UObject/StrongObjectPtr.h"
#include <picorobot/contact.hpp>
#include <picorobot/dashboard.hpp>
#include <picorobot/environment.hpp>
#include <picorobot/interactor.hpp>
#include <picorobot/light.hpp>
#include <picorobot/mesh.hpp>
#include <picorobot/partitions.hpp>
#include <picorobot/primitives.hpp>
#include <picorobot/scene.hpp>

namespace robotview {
// A single handedness conversion at the renderer boundary. Scale only translations.
inline FVector Direction(pr::Vec V) {
    return FVector(V.y, V.x, V.z);
}
inline FVector Cm(pr::Vec V) {
    return 100.0 * Direction(V);
}
inline FQuat Attitude(pr::Quat Q) {
    return FQuat(-Q.y, -Q.x, -Q.z, Q.w).GetNormalized();
}
inline FTransform Local(pr::Pose P) {
    return FTransform(Attitude(P.r), Cm(P.p));
}
inline pr::Vec Metres(FVector V) {
    return {float(V.Y * .01), float(V.X * .01), float(V.Z * .01)};
}
inline pr::Pose PoseOf(FVector P, FQuat Q) {
    return {Metres(P), {float(-Q.Y), float(-Q.X), float(-Q.Z), float(Q.W)}};
}
inline FLinearColor Paint(unsigned C) {
    return FLinearColor::FromSRGBColor(FColor(uint8(C >> 16), uint8(C >> 8), uint8(C)));
}

struct FTriangles {
    TArray<FVector> Vertices, Normals;
    TArray<FVector2D> UV, LightUV, Properties, BodyXY;
    TArray<FProcMeshTangent> Tangents;
    TArray<int32> Indices;
    TArray<FLinearColor> Colors;
    void Add(pr::Vec P, pr::Vec Normal, FLinearColor Color, FVector2D Tex = FVector2D::ZeroVector) {
        Vertices.Add(Cm(P));
        Normals.Add(Direction(Normal).GetSafeNormal());
        Colors.Add(Color);
        UV.Add(Tex);
    }
    void Set(UProceduralMeshComponent* Component, int32 Slot, UMaterialInterface* Material) const {
        if (!Vertices.Num()) {
            Component->ClearMeshSection(Slot);
            return;
        }
        Component->CreateMeshSection_LinearColor(Slot, Vertices, Indices, Normals, UV, LightUV,
                                                 Properties, BodyXY, Colors, Tangents, false,
                                                 false);
        Component->SetMaterial(Slot, Material);
    }
    // Reuse scratch space and the render proxy for the laser, tracked hands
    // and contact decals. A pinch or a change of visible joints can change
    // connectivity even if vertex counts happen to match.
    void Reset() {
        Vertices.Reset();
        Normals.Reset();
        UV.Reset();
        LightUV.Reset();
        Properties.Reset();
        BodyXY.Reset();
        Tangents.Reset();
        Indices.Reset();
        Colors.Reset();
    }
    void Refresh(UProceduralMeshComponent* Component, UMaterialInterface* Material) const {
        const auto* Section = Component->GetProcMeshSection(0);
        if (Vertices.IsEmpty()) {
            if (Section && !Section->ProcVertexBuffer.IsEmpty())
                Component->ClearMeshSection(0);
            return;
        }
        if (Section && Component->GetMaterial(0) == Material &&
            Section->ProcVertexBuffer.Num() == Vertices.Num() &&
            Section->ProcIndexBuffer.Num() == Indices.Num() &&
            FMemory::Memcmp(Section->ProcIndexBuffer.GetData(), Indices.GetData(),
                            Indices.Num() * sizeof(int32)) == 0) {
            Component->UpdateMeshSection_LinearColor(0, Vertices, Normals, UV, LightUV, Properties,
                                                     BodyXY, Colors, Tangents, false);
            return;
        }
        Set(Component, 0, Material);
    }
    void Append(const pr::Part& P, const pr::Geometry& Geometry) {
        int32 Base = Vertices.Num();
        auto Size = P.size;
        for (const auto& V : Geometry.vertices) {
            pr::Vec Point{V.p.x * Size.x, V.p.y * Size.y, V.p.z * Size.z};
            pr::Vec N{V.n.x / Size.x, V.n.y / Size.y, V.n.z / Size.z};
            Add(P.pose.point(Point), P.pose.r.rotate(N), Paint(P.color));
        }
        for (auto I : Geometry.indices)
            Indices.Add(Base + int32(I));
    }
};

struct FBenchView {
    USceneComponent* Anchor = nullptr;
    TStrongObjectPtr<UMaterialInterface> RigTemplate, Shell, Prop, Source, Shadow, Glow,
        PanelTemplate;
    UMaterialInstanceDynamic *Screen = nullptr, *Rig = nullptr;
    TStrongObjectPtr<UMaterialInstanceDynamic> ContactSurface;
    bool bHasFootprints = false;
    UTexture2D* Atlas = nullptr;
    UProceduralMeshComponent *Feedback = nullptr, *Panels = nullptr, *Contacts = nullptr,
                             *Stand = nullptr;
    TArray<UProceduralMeshComponent*> RoomParts, Segments, Objects;
    struct FDressing {
        TArray<int32> Sections;
        bool bDetached = false;
    };
    TArray<FDressing> Dressings;
    TArray<int32> Bindings;
    pr::LightVolume Lighting;
    pr::Partitions Partitions;
    TArray<UProceduralMeshComponent*> Fixed;
    pr::Scene Overlay;
    FTriangles Extras, Patches;
    void Illuminate(UProceduralMeshComponent* Part, pr::Vec Position,
                    pr::SupportPlane Plane = pr::noSupport);
    TArray<UMaterialInstanceDynamic*> Surfaces;
    std::array<pr::Geometry, int(pr::Shape::Count)> Primitives;
    std::vector<pr::Pose> Links;
    const pr::Robot* Config = nullptr;
    const pr::World* World = nullptr;
    pr::ui::Canvas Canvas;
    pr::Sheet LastSheet;
    pr::Event LastHover{};
    FLinearColor Orientation = FLinearColor::Black;
    double LastUpdate = -1;
    int Height = 0;
    UProceduralMeshComponent* Component();
    bool Open(USceneComponent* Parent);
#if WITH_EDITOR
    bool MaterialsCompiling() const;
#endif
    bool SetWorld(const pr::World& Value);
    bool SetRobot(const pr::Robot& Robot);
    bool Render(const pr::Interactor& Op, double Now, pr::Vec ViewPosition);
    void UpdateVisibility(UProceduralMeshComponent* Part, const FDressing* Dressing = nullptr);
    void UpdatePanel(const pr::Interactor& Op, double Now);
    void Occlusion(const pr::Workcell& Cell);
    UTexture2D* Texture(const FString& Name) const;
};
} // namespace robotview
