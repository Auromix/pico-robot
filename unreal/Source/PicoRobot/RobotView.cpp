#include "RobotView.h"
#include "GameFramework/Actor.h"
#include "Misc/PackageName.h"
#include <picorobot/contact.hpp>
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif

namespace robotview {
namespace {
void Remove(TArray<UProceduralMeshComponent*>& Components) {
    for (auto* C : Components) {
        C->GetOwner()->RemoveInstanceComponent(C);
        C->DestroyComponent();
    }
    Components.Reset();
}
FLinearColor RGB(uint8 R, uint8 G, uint8 B, uint8 A = 255) {
    return FLinearColor(float(R) / 255.f, float(G) / 255.f, float(B) / 255.f, float(A) / 255.f);
}
void BuildTangents(FTriangles& Mesh) {
    Mesh.Tangents.SetNum(Mesh.Vertices.Num());
    for (int32 J = 0; J < Mesh.Indices.Num(); J += 3) {
        auto A = Mesh.Indices[J], B = Mesh.Indices[J + 1], C = Mesh.Indices[J + 2];
        auto U = Mesh.UV[B] - Mesh.UV[A], V = Mesh.UV[C] - Mesh.UV[A];
        auto X = Mesh.Vertices[B] - Mesh.Vertices[A], Y = Mesh.Vertices[C] - Mesh.Vertices[A];
        double Det = U.X * V.Y - U.Y * V.X;
        auto Tx = FMath::Abs(Det) > 1.e-10 ? (X * V.Y - Y * U.Y) / Det : X;
        auto Ty = FMath::Abs(Det) > 1.e-10 ? (Y * U.X - X * V.X) / Det : Y;
        for (int32 K : {A, B, C}) {
            FVector N = Mesh.Normals[K];
            FVector Tangent = (Tx - N * FVector::DotProduct(N, Tx)).GetSafeNormal();
            if (Tangent.IsNearlyZero()) {
                FVector Spare;
                N.FindBestAxisVectors(Tangent, Spare);
            }
            Mesh.Tangents[K] = FProcMeshTangent(
                Tangent, FVector::DotProduct(FVector::CrossProduct(N, Tangent), Ty) < 0);
        }
    }
}
} // namespace
UProceduralMeshComponent* FBenchView::Component() {
    auto* C = NewObject<UProceduralMeshComponent>(Anchor->GetOwner());
    Anchor->GetOwner()->AddInstanceComponent(C);
    C->SetMobility(EComponentMobility::Movable);
    C->SetupAttachment(Anchor);
    C->SetCastShadow(false);
    C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    C->SetGenerateOverlapEvents(false);
    C->SetCanEverAffectNavigation(false);
    C->RegisterComponent();
    return C;
}
bool FBenchView::Open(USceneComponent* Parent) {
    Anchor = Parent;
    auto Load = [](const TCHAR* Name) {
        auto Path = FString::Printf(TEXT("/Game/RobotMaterials/%s.%s"), Name, Name);
        return LoadObject<UMaterialInterface>(nullptr, *Path);
    };
    RigTemplate.Reset(Load(TEXT("M_Rig")));
    Shell.Reset(Load(TEXT("M_Shell")));
    Prop.Reset(Load(TEXT("M_Object")));
    Source.Reset(Load(TEXT("M_Source")));
    Glow.Reset(Load(TEXT("M_Glow")));
    Shadow.Reset(Load(TEXT("M_Occlusion")));
    PanelTemplate.Reset(Load(TEXT("M_Panel")));
    if (!RigTemplate.IsValid() || !Shell.IsValid() || !Prop.IsValid() || !Source.IsValid() ||
        !Glow.IsValid() || !Shadow.IsValid() || !PanelTemplate.IsValid())
        return false;
    Primitives[0].cube(false);
    Primitives[1].cube(true);
    Primitives[2].round(false);
    Primitives[3].round(true);
    Feedback = Component();
    Panels = Component();
    Contacts = Component();
    Stand = Component();
    TArray<uint8> Font;
    if (!FFileHelper::LoadFileToArray(
            Font, *(FPaths::ProjectContentDir() / TEXT("Scenes/interface.prfont"))) ||
        !Canvas.font.read(Font.GetData(), Font.Num()))
        return false;
    Screen = UMaterialInstanceDynamic::Create(PanelTemplate.Get(), Panels);
    Atlas = UTexture2D::CreateTransient(pr::atlasWidth, pr::atlasHeight, PF_R8G8B8A8);
    if (!Atlas || !Screen)
        return false;
    Atlas->SRGB = true;
    Atlas->Filter = TF_Bilinear;
    Atlas->NeverStream = true;
    Atlas->AddressX = TA_Clamp;
    Atlas->AddressY = TA_Clamp;
    Atlas->UpdateResource();
    Screen->SetTextureParameterValue(TEXT("Dashboard"), Atlas);
    Panels->SetMaterial(0, Screen);
    return true;
}
UTexture2D* FBenchView::Texture(const FString& Name) const {
    FString Id = UTF8_TO_TCHAR(World->id.data());
    auto Path = FString::Printf(TEXT("/Game/EnvironmentTextures/%s/%s.%s"), *Id, *Name, *Name);
    return LoadObject<UTexture2D>(nullptr, *Path);
}
bool FBenchView::SetWorld(const pr::World& Value) {
    FString Id = UTF8_TO_TCHAR(Value.id.data());
    auto Path = FPaths::ProjectContentDir() / TEXT("Scenes") / (Id + TEXT(".prscene"));
    TArray<uint8> Raw;
    pr::Environment Mesh;
    if (!FFileHelper::LoadFileToArray(Raw, *Path) || !Mesh.read(Value, Raw.GetData(), Raw.Num())) {
        UE_LOG(LogTemp, Error, TEXT("PicoRobot scene data mismatch %s"), *Id);
        return false;
    }
    Raw.Empty();
    Lighting = {};
    auto Volume = FPaths::ProjectContentDir() / TEXT("Scenes") / (Id + TEXT(".prlight"));
    if (FPaths::FileExists(Volume)) {
        if (!FFileHelper::LoadFileToArray(Raw, *Volume) ||
            !Lighting.read(Value, Raw.GetData(), Raw.Num())) {
            UE_LOG(LogTemp, Error, TEXT("PicoRobot invalid light volume %s"), *Id);
            return false;
        }
        Raw.Empty();
        UE_LOG(LogTemp, Display, TEXT("PicoRobot illumination samples=%d"),
               int32(Lighting.cells.size()));
    }
    Remove(RoomParts);
    World = &Value;
    Surfaces.Reset();
    Orientation = FLinearColor::Black;
    Objects.Init(nullptr, World->count);
    TMap<int32, UProceduralMeshComponent*> Zones;
    TMap<FString, UMaterialInstanceDynamic*> Variants;
    auto* Transport = Texture(TEXT("irradiance"));
    auto* Interior = Texture(TEXT("interior"));
    if (!Transport || !Interior)
        return false;
    Rig = UMaterialInstanceDynamic::Create(RigTemplate.Get(), Stand);
    Rig->SetTextureParameterValue(TEXT("Interior"), Interior);
    Surfaces.Add(Rig);
    Config = nullptr;
    ContactSurface.Reset(UMaterialInstanceDynamic::Create(Shadow.Get(), Contacts));
    if (!ContactSurface.IsValid())
        return false;
    const auto SupportPath = FString::Printf(TEXT("/Game/EnvironmentTextures/%s/supports"), *Id);
    bHasFootprints = FPackageName::DoesPackageExist(SupportPath);
    if (bHasFootprints) {
        auto* Map = Texture(TEXT("supports"));
        if (!Map)
            return false;
        ContactSurface->SetTextureParameterValue(TEXT("Footprints"), Map);
    }
    int32 Detailed = 0;
    for (const auto& Part : Mesh.batches) {
        int32 Key = Part.item >= 0 ? Part.item : -1 - int32(Part.zone);
        auto*& C = Zones.FindOrAdd(Key);
        if (!C) {
            C = Component();
            RoomParts.Add(C);
            if (Key >= 0)
                Objects[Key] = C;
        }
        FString Tex = UTF8_TO_TCHAR(Part.texture.c_str());
        auto MaterialKey = FString::FromInt(int32(Part.kind)) + TEXT("/") + Tex;
        auto*& Surface = Variants.FindOrAdd(MaterialKey);
        bool bFlat = Tex == TEXT("plain") || Tex == TEXT("light");
        // Albedo-only atlases work for every pack. Relief and roughness form an optional pair.
        const auto SourcePath = FString::Printf(TEXT("/Game/EnvironmentTextures/%s/%s"), *Id, *Tex);
        bool bDetail = !bFlat && Part.kind != 2 &&
                       FPackageName::DoesPackageExist(SourcePath + TEXT("_normal"));
        if (!Surface) {
            auto* Master = Part.kind == 0   ? Shell.Get()
                           : Part.kind == 1 ? Prop.Get()
                                            : Source.Get();
            Surface = UMaterialInstanceDynamic::Create(Master, C);
            auto* Diffuse =
                bFlat ? LoadObject<UTexture2D>(
                            nullptr,
                            TEXT("/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture"))
                      : Texture(Tex);
            if (!Surface || !Diffuse)
                return false;
            Surface->SetTextureParameterValue(TEXT("Diffuse"), Diffuse);
            if (Part.kind == 2) {
                Surface->SetScalarParameterValue(TEXT("Power"), Tex == TEXT("sky") ? 4.4f : 3.2f);
            } else {
                Surface->SetVectorParameterValue(
                    TEXT("ScaleRGB"), FLinearColor(Part.gain[0], Part.gain[1], Part.gain[2], 1));
                Surface->SetScalarParameterValue(TEXT("Bias"), Part.gain[3]);
                Surface->SetTextureParameterValue(TEXT("Interior"), Interior);
                if (Part.kind == 0)
                    Surface->SetTextureParameterValue(TEXT("Transport"), Transport);
                if (bDetail) {
                    ++Detailed;
                    auto* N = Texture(Tex + TEXT("_normal"));
                    auto* R = Texture(Tex + TEXT("_rough"));
                    if (!N || !R)
                        return false;
                    Surface->SetTextureParameterValue(TEXT("Detail"), N);
                    Surface->SetTextureParameterValue(TEXT("Microsurface"), R);
                }
                Surfaces.Add(Surface);
            }
        }
        FTriangles Batch;
        for (auto& V : Part.vertices) {
            pr::Vec N{float(V.normal[0]), float(V.normal[1]), float(V.normal[2])};
            Batch.Add(V.p, N, RGB(V.color[0], V.color[1], V.color[2], V.rough), {V.uv[0], V.uv[1]});
            Batch.LightUV.Add({V.uv[2], V.uv[3]});
            Batch.Properties.Add({double(V.color[3]) / 255., bDetail ? .27 : 0.});
        }
        for (auto I : Part.indices)
            Batch.Indices.Add(int32(I));
        BuildTangents(Batch);
        Batch.Set(C, C->GetNumSections(), Surface);
    }
    UE_LOG(LogTemp, Display, TEXT("PicoRobot scene %s batches=%d meshes=%d faces=%d objects=%d"),
           *Id, int32(Mesh.batches.size()), RoomParts.Num(), int32(Mesh.triangles), Objects.Num());
    UE_LOG(LogTemp, Display, TEXT("PicoRobot textured materials=%d relief=%d footprints=%d"),
           Variants.Num(), Detailed, int32(bHasFootprints));
    return true;
}
bool FBenchView::SetRobot(const pr::Robot& Robot) {
    auto Name = FString(UTF8_TO_TCHAR(Robot.id.data()));
    FString Path = FPaths::ProjectContentDir() / TEXT("Robots") / (Name + TEXT(".prmesh"));
    TArray<uint8> Data;
    pr::Visual Shape;
    if (!FFileHelper::LoadFileToArray(Data, *Path) ||
        !Shape.read(Robot, Data.GetData(), Data.Num())) {
        UE_LOG(LogTemp, Error, TEXT("PicoRobot missing or corrupt robot %s"), *Name);
        return false;
    }
    Remove(Segments);
    Bindings.Reset();
    for (const auto& Part : Shape.sections) {
        FTriangles Mesh;
        for (uint32 I = Part.vertex; I < Part.vertex + Part.vertexCount; ++I) {
            auto& V = Shape.vertices[I];
            Mesh.Add(V.point, V.normal, RGB(V.color[0], V.color[1], V.color[2], V.color[3]),
                     {V.coating[0] / 255., V.coating[1] / 255.});
            Mesh.LightUV.Add({V.coating[2] / 255., 1.});
        }
        for (uint32 J = Part.first; J < Part.first + Part.indexCount; ++J)
            Mesh.Indices.Add(int32(Shape.indices[J] - Part.vertex));
        auto* Piece = Component();
        Mesh.Set(Piece, 0, Rig);
        Segments.Add(Piece);
        Bindings.Add(int32(Part.link));
    }
    FTriangles Mount;
    for (int I = 0; I < Robot.rig->mountCount; ++I) {
        const auto& M = Robot.rig->mounts[I];
        Mount.Append({pr::Shape::Rounded, {M.center, {}}, M.size, 0xa4a8ac}, Primitives[1]);
    }
    Mount.Set(Stand, 0, Rig);
    if (Robot.rig->mountCount)
        Illuminate(Stand, Robot.rig->mounts[0].center);
    Config = &Robot;
    UE_LOG(LogTemp, Display, TEXT("PicoRobot loaded %s, %d visual links, %d triangles"), *Name,
           Bindings.Num(), int32(Shape.indices.size() / 3));
    return true;
}
void FBenchView::UpdatePanel(const pr::Interactor& Op, double Now) {
    if (Op.menu.hidden()) {
        Panels->SetVisibility(false);
        return;
    }
    Panels->SetVisibility(true);
    Panels->SetRelativeTransform(Local(Op.panel.pose));
    const int32 H = Op.menu.height();
    const bool Changed = H != Height;
    if (Changed) {
        Height = H;
        FTriangles Quad;
        for (int I = 0; I < 4; ++I) {
            float U = (I == 1 || I == 2) ? 1 : 0, V = I >= 2 ? 0 : 1;
            Quad.Add({(U - .5f) * Op.panel.width, 0, (.5f - V) * Op.panel.height}, -pr::forward,
                     FLinearColor::White,
                     {(.5 + U * (pr::atlasWidth - 1)) / pr::atlasWidth,
                      (.5 + V * (H - 1)) / pr::atlasHeight});
        }
        Quad.Indices.Append({0, 1, 2, 0, 2, 3});
        Quad.Set(Panels, 0, Screen);
    }
    if (!Changed && Op.hover == LastHover && Now - LastUpdate < .115)
        return;
    LastUpdate = Now;
    auto Sheet = pr::dashboard(Op.cell, Op.menu);
    if (!Changed && Op.hover == LastHover && Sheet == LastSheet)
        return;
    LastHover = Op.hover;
    LastSheet = std::move(Sheet);
    LastSheet.paint(Canvas, LastHover);
    auto* Bytes = static_cast<uint8*>(FMemory::Malloc(Canvas.pixels.size() * 4));
    FMemory::Memcpy(Bytes, Canvas.pixels.data(), Canvas.pixels.size() * 4);
    auto* Region = new FUpdateTextureRegion2D(0, 0, 0, 0, pr::atlasWidth, H);
    Atlas->UpdateTextureRegions(0, 1, Region, pr::atlasWidth * 4, 4, Bytes,
                                [](uint8* Data, const FUpdateTextureRegion2D* R) {
                                    FMemory::Free(Data);
                                    delete R;
                                });
}
void FBenchView::Occlusion(const pr::Workcell& Cell) {
    FTriangles Patches;
    auto Stamp = [&](const pr::Stamp& Patch, int32 Index = 0) {
        if (Patch.opacity < .014f)
            return;
        int32 Base = Patches.Vertices.Num();
        for (int I = 0; I < 4; ++I) {
            float U = (I == 1 || I == 2) ? 1 : 0, V = I >= 2 ? 0 : 1;
            Patches.Add(Patch.corner(U, V), pr::up,
                        FLinearColor(Patch.box, Patch.soft, bHasFootprints ? Patch.resting : 0,
                                     Patch.opacity),
                        {U, V});
            // Local V points along scene +Y. Atlas rows increase downwards.
            Patches.LightUV.Add({(Index % pr::supportGrid + U) / pr::supportGrid,
                                 (Index / pr::supportGrid + 1.0 - V) / pr::supportGrid});
        }
        Patches.Indices.Append({Base, Base + 1, Base + 2, Base, Base + 2, Base + 3});
    };
    for (int I = 0; I < World->count; ++I) {
        const auto& Item = World->items[I];
        if (Item.movable())
            Stamp(pr::contactShadow(*World, Item, Cell.itemPose(I)), I);
    }
    auto Project = [&](pr::Vec Point, float Width, float Depth, float Radius, float Opacity) {
        Stamp(pr::projectShadow(*World, Point, pr::right, {Width, Depth, 2 * Radius}, false,
                                Opacity));
    };
    for (int A = 0; A < Config->arms; ++A) {
        auto Points = pr::forwardKinematics(*Config, A, Cell.state.arms[A]);
        Project(Points.tcp.p, .17f, .112f, .035f, .42f);
        Project(Points.wrist, .205f, .19f, .11f, .41f);
        Project(Points.elbow, .247f, .235f, .09f, .44f);
    }
    if (!Config->rig->mountCount)
        Project({0, .562f, -.48f}, .73f, .68f, .32f, .57f);
    Patches.Set(Contacts, 0, ContactSurface.Get());
}
void FBenchView::Illuminate(UProceduralMeshComponent* Part, pr::Vec Position) {
    // Quantise below display precision so settled objects do not dirty the render state.
    auto Coeff = Lighting.sample(Position);
    for (float& Value : Coeff)
        Value = FMath::RoundToFloat(Value * 512.f) * (1.f / 512.f);
    Part->SetCustomPrimitiveDataFloatArray(
        0, TConstArrayView<float>(Coeff.data(), int32(Coeff.size())));
}
bool FBenchView::Render(const pr::Interactor& Op, double Now) {
    auto& Cell = Op.cell;
    Anchor->SetRelativeTransform(Local(Op.origin));
    const bool bNewRoom = World != &Cell.world();
    const bool bNewRig = bNewRoom || Config != &Cell.robot();
    bool bMoved = bNewRig;
    if (bNewRoom && !SetWorld(Cell.world()))
        return false;
    if (bNewRig && !SetRobot(Cell.robot()))
        return false;
#if WITH_EDITOR
    // On first use after an authoring build, the Mac editor can still be
    // compiling materials and normal maps. Never present those placeholders.
    if (bNewRoom)
        FAssetCompilingManager::Get().FinishAllCompilation();
#endif
    auto Heading = Op.origin.r.rotate(pr::forward);
    FLinearColor Value(Heading.y, Heading.x, 1, 1);
    if (!Value.Equals(Orientation)) {
        for (auto* M : Surfaces)
            M->SetVectorParameterValue(TEXT("Room"), Value);
        Orientation = Value;
    }
    pr::nodeTransforms(*Config, Cell.state, Links);
    for (int32 I = 0; I < Bindings.Num(); ++I) {
        const auto& T = Links[Bindings[I]];
        auto Transform = Local(T);
        if (bNewRig || !Segments[I]->GetRelativeTransform().Equals(Transform, .00001)) {
            Segments[I]->SetRelativeTransform(Transform);
            Illuminate(Segments[I], T.p);
            bMoved = true;
        }
    }
    for (int32 I = 0; I < Objects.Num(); ++I) {
        auto T = Cell.itemPose(I);
        auto Transform = Local(T);
        if (bNewRoom || !Objects[I]->GetRelativeTransform().Equals(Transform, .00001)) {
            Objects[I]->SetRelativeTransform(Transform);
            Illuminate(Objects[I], T.p + pr::up * FMath::Min(.097f, .31f * World->items[I].size.z));
            bMoved |= World->items[I].movable();
        }
    }
    pr::Scene Overlay;
    Overlay.overlay(Op);
    FTriangles Extras;
    for (const auto& Part : Overlay.parts)
        Extras.Append(Part, Primitives[size_t(Part.shape)]);
    Extras.Set(Feedback, 0, Glow.Get());
    if (bMoved)
        Occlusion(Cell);
    UpdatePanel(Op, Now);
    return true;
}
} // namespace robotview
