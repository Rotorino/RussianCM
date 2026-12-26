using System.Numerics;
using System.Linq;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Maths;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly Dictionary<(EntityUid Parent, Vector2 Source), CMU3DSceneSurface> _vaseHosts = [];
    private static readonly ProtoId<CMU3DModelPrototype> LeaningBlueBouquet = "CMU3DPlanetBlueVaseOverHorizonFlower";
    private static readonly ProtoId<CMU3DModelPrototype> MemorialFlowerEdge = "CMU3DPlanetMemorialFlowerEdge";
    private static readonly ProtoId<CMU3DModelPrototype> WreathOnFlowers = "CMU3DPlanetClothingHeadHatFlowerWreathOnFlowers";
    private static readonly ProtoId<CMU3DModelPrototype> MedalOnFlowers = "CMU3DPlanetRMCMedalBronzeServiceOnFlowers";
    private static readonly ProtoId<CMU3DModelPrototype> PoppyOnMedal = "CMU3DPlanetFoodPoppyOnMedal";
    private static readonly ProtoId<CMU3DModelPrototype> EmeraldOnWreath = "CMU3DPlanetRMCMedalEmeraldServiceOnFlowers";

    private CMU3DSceneMatch FlowerContactModel(EntityUid uid, string prototype, CMU3DSceneMatch original, SpriteComponent source)
    {
        ProtoId<CMU3DModelPrototype>? pose = (prototype, original.Model.ID) switch
        {
            ("RMCFlowerVaseBlue","CMU3DPlanetRMCFlowerVaseBlue") when Contact("RMCHorizonFlower",.082651f,.495626f) => LeaningBlueBouquet,
            ("CMMemorial","CMU3DCMMemorialMaintainersDecorFinalCloud") when Contact("RMCHorizonFlower",.725414f,-.064697f,false) => MemorialFlowerEdge,
            ("ClothingHeadHatFlowerWreath","CMU3DPlanetClothingHeadHatFlowerWreath") when Contact("FoodPoppy",-.292684f,.193258f) => WreathOnFlowers,
            ("RMCMedalBronzeService","CMU3DPlanetRMCMedalBronzeService") when Contact("RMCHorizonFlower",-.185668f,.264558f) &&
                Contact("FoodPoppy",.338428f,.114197f) => MedalOnFlowers,
            ("RMCMedalEmeraldService","CMU3DPlanetRMCMedalEmeraldService") when
                Contact("ClothingHeadHatFlowerWreath",-.114858f,.269268f,relativeYaw: MathF.PI) => EmeraldOnWreath,
            ("FoodPoppy","CMU3DPlanetFoodPoppy") when Contact("RMCMedalEmeraldService",.275446f,.084886f) &&
                Contact("ClothingHeadHatFlowerWreath",.160588f,.354154f,relativeYaw: MathF.PI) => PoppyOnMedal,
            _ => (ProtoId<CMU3DModelPrototype>?)null
        };
        return pose is {} id && _prototypes.TryIndex(id,out var model) ? original with { Model = model } : original;

        bool Contact(string flower, float x, float y, bool above = true, float relativeYaw = 0) =>
            HasFlowerContact(uid,source,flower,new Vector2(x,y),above,relativeYaw);
    }

    private bool HasFlowerContact(EntityUid uid, SpriteComponent source, string prototype, Vector2 flowerOffset,
        bool aboveFlower, float relativeYaw)
    {
        if (source.Offset != Vector2.Zero || source.Scale != Vector2.One || source.Rotation != Angle.Zero ||
            _catalog?.Resolve(prototype) is not { Exact: true } flower)
            return false;
        var xform = Transform(uid);
        var yaw = (float)_transform.GetWorldRotation(uid).Theta;
        var center = _transform.GetWorldPosition(xform) +
            CMU3DSpriteAppearance.RotateOffset(flowerOffset,yaw);
        var margin = new Vector2(.01f);
        _wallTargets.Clear();
        _lookup.GetEntitiesIntersecting(xform.MapID,new Box2(center-margin,center+margin),_wallTargets,LookupFlags.Uncontained);
        foreach (var (other,sprite) in _wallTargets)
        {
            if (MetaData(other).EntityPrototype?.ID != prototype || Transform(other).ParentUid != xform.ParentUid ||
                !sprite.Visible || sprite.Color.A <= 0 || sprite.Offset != Vector2.Zero || sprite.Scale != Vector2.One ||
                sprite.Rotation != Angle.Zero || Vector2.DistanceSquared(center,_transform.GetWorldPosition(other)) >= .00002f*.00002f ||
                MathF.Abs(MathF.IEEERemainder((float)_transform.GetWorldRotation(other).Theta-yaw-relativeYaw,MathF.Tau)) > 1e-5f)
                continue;
            var order = FlowerSortOrder(uid,source).CompareTo(FlowerSortOrder(other,sprite));
            if (aboveFlower ? order <= 0 : order >= 0)
                continue;
            var layers = sprite.AllLayers.Where(l => l.Visible).ToArray();
            if (layers.Length == 1 && layers[0].RsiState.Name == flower.Model.ReferenceState &&
                CMU3DSourceReference.Matches(layers[0].ActualRsi?.Path.ToString(),flower.Model.ReferenceRsi))
                return true;
        }
        return false;
    }

    private void CollectVaseHost(EntityUid uid, CMU3DModelPrototype model, Vector2 position, float yaw,
        IReadOnlyList<CMU3DModelPart>? resolved)
    {
        var label = model.ID switch
        {
            "CMU3DBookcase" => "shelf board",
            "CMU3DFilingCabinet" => "top cap",
            "CMU3DRequisitionDesk" => "tabletop inset",
            _ => null
        };
        if (label == null)
            return;
        var key = (Transform(uid).ParentUid, _transform.GetWorldPosition(uid));
        foreach (var part in resolved ?? model.Parts)
        {
            if (part.Label != label || !part.Valid || part.Yaw != 0 || part.Pitch != 0)
                continue;
            if (!_vaseHosts.TryGetValue(key,out var cap) || part.Max.Z > cap.Max.Z ||
                part.Max.Z == cap.Max.Z && uid.Id < cap.Source.Id)
                _vaseHosts[key] = new CMU3DSceneSurface(uid,position,yaw,part.Min,part.Max);
        }
    }

    private static Vector2 VaseSeat(Vector2 relative, Vector2 low, Vector2 high, CMU3DSceneSurface cap)
    {
        var min = new Vector2(cap.Min.X,cap.Min.Y)-low;
        var max = new Vector2(cap.Max.X,cap.Max.Y)-high;
        return Vector2.Clamp(relative,min,max);
    }

    private bool TryVaseSupport(EntityUid parent, Vector2 position, float yaw, Vector2 low, Vector2 high, out float top)
    {
        top = 0;
        foreach (var (key, cap) in _vaseHosts)
        {
            if (key.Parent != parent || MathF.Abs(MathF.IEEERemainder(cap.Yaw - yaw, MathF.Tau)) > .00001f)
                continue;
            var relative = CMU3DSpriteAppearance.RotateOffset(position - cap.Position, -yaw);
            if (relative.X + low.X >= cap.Min.X && relative.X + high.X <= cap.Max.X &&
                relative.Y + low.Y >= cap.Min.Y && relative.Y + high.Y <= cap.Max.Y)
                top = MathF.Max(top, cap.Max.Z);
        }
        return top > 0;
    }

    // CMU14 - floor grass is drawn below items. Flatten only the raised
    // blades crossing the vessel strip, keeping the entire painted root plane.
    private bool SeatVaseInGrass(EntityUid uid, Vector2 position, EntityUid parent, Vector2 low, Vector2 high)
    {
        var bush = false;
        var grass = 0;
        foreach (var (other, site) in _hatSites)
        {
            if (!site.Exact || site.Pivot != position || Transform(other).ParentUid != parent)
                continue;
            if (site.Model == "CMU3DRMCGrassa1")
                grass++;
            bush |= site.Model == "CMU3DRMCBushd1";
        }
        if (grass != 2)
            return false;

        // The bush backing reaches the lower vessel. Move it just clear.
        var shift = bush ? -5f / 64 : 0;
        var root = 0f;
        for (var i = _boxes.Count - 1; i >= 0; i--)
        {
            var box = _boxes[i];
            if (box.Source is not { } other || !_hatSites.TryGetValue(other, out var site) ||
                !site.Exact || site.Model != "CMU3DRMCGrassa1" || site.Pivot != position ||
                Transform(other).ParentUid != parent)
                continue;
            if (box.SurfaceIndex != 0)
            {
                root = MathF.Max(root, box.Center.Z + box.HalfSize.Z);
                continue;
            }
            var x = box.Center.X - position.X;
            if (x + box.HalfSize.X > low.X && x - box.HalfSize.X < high.X &&
                box.Center.Y - box.HalfSize.Y < position.Y + high.Y + shift)
                _boxes.RemoveAt(i);
        }
        _surfaceOffsets[uid] = new Vector3(0, shift, root + .002f);
        return true;
    }

    private void PlaceFlowerVases()
    {
        foreach (var vase in _surfaceProps)
        {
            if (!vase.Exact || vase.Model.ReferencePrototype is not ("RMCFlowerVase" or "RMCFlowerVaseBlue") ||
                !_surfaceOffsets.TryGetValue(vase.Uid,out var offset) ||
                !TryComp(vase.Uid,out SpriteComponent? sprite))
                continue;
            var vesselBack = float.NegativeInfinity;
            var low = new Vector2(float.PositiveInfinity);
            var high = new Vector2(float.NegativeInfinity);
            foreach (var part in vase.Model.Parts)
            {
                if (!part.Label.StartsWith("vessel",StringComparison.Ordinal))
                    continue;
                vesselBack = MathF.Max(vesselBack, part.Max.Y);
                if (part.Min.Z != 0)
                    continue;
                low = Vector2.Min(low,new Vector2(part.Min.X,part.Min.Y));
                high = Vector2.Max(high,new Vector2(part.Max.X,part.Max.Y));
            }
            if (!float.IsFinite(low.X))
                continue;
            var parent = Transform(vase.Uid).ParentUid;
            if (_vaseHosts.TryGetValue((parent,_transform.GetWorldPosition(vase.Uid)),out var cap))
            {
                if (MathF.Abs(MathF.IEEERemainder(cap.Yaw-vase.Yaw,MathF.Tau))>1e-5f)
                    continue;
                var relative = CMU3DSpriteAppearance.RotateOffset(vase.Position-cap.Position,-vase.Yaw);
                if (relative.Y is <0 or >1.5f || MathF.Abs(relative.X)>1)
                    continue;
                var point = VaseSeat(relative,low,high,cap);
                _surfaceOffsets[vase.Uid] = new Vector3(CMU3DSpriteAppearance.RotateOffset(point-relative,vase.Yaw),cap.Max.Z+.002f);
            }
            // CMU14 - two filing cabinets sharing a saved cell can separate in physics.
            // Only lift a vase when the live cap still supports its entire foot.
            else if (offset == Vector3.Zero && TryVaseSupport(parent, vase.Position, vase.Yaw, low, high, out var top))
                _surfaceOffsets[vase.Uid] = new Vector3(0, 0, top + .002f);
            else if (sprite.Offset==Vector2.Zero && offset.Z==0)
            {
                if (vase.Model.ID == "CMU3DPlanetRMCFlowerVase" && vase.Yaw == 0 && offset == Vector3.Zero &&
                    SeatVaseInGrass(vase.Uid, vase.Position, parent, low, new Vector2(high.X, vesselBack)))
                    continue;
                // CMU14 - the memorial can push the horizon flower out of the leaning
                // pose. Clear the raised medal rim by a quarter source pixel.
                if (vase.Model.ID == "CMU3DPlanetRMCFlowerVaseBlue" && vase.Yaw == 0 &&
                    _surfaceProps.Any(peer => peer.Exact && peer.Model.ID == "CMU3DPlanetRMCMedalEmeraldServiceOnFlowers" &&
                        peer.Yaw == 0 && Transform(peer.Uid).ParentUid == parent &&
                        Vector2.DistanceSquared(peer.Position - vase.Position, new Vector2(-.136099f, -.285624f)) < .00002f * .00002f &&
                        _surfaceOffsets.TryGetValue(peer.Uid, out var liftMedal) && liftMedal == Vector3.Zero))
                    _surfaceOffsets[vase.Uid] = new Vector3(0, -1f / 128, 0);
                foreach (var flower in _surfaceProps)
                {
                    if (!flower.Exact || flower.Model.ID!="CMU3DPlanetFoodPoppy" || Transform(flower.Uid).ParentUid!=parent ||
                        !_surfaceOffsets.TryGetValue(flower.Uid,out var lift) || lift!=Vector3.Zero ||
                        Vector2.DistanceSquared(vase.Position,flower.Position)>2 ||
                        MathF.Abs(MathF.IEEERemainder(flower.Yaw-vase.Yaw,MathF.Tau))>1e-5f)
                        continue;
                    var delta = CMU3DSpriteAppearance.RotateOffset(flower.Position-vase.Position,-vase.Yaw);
                    foreach (var part in flower.Model.Parts)
                    {
                        if (part.Surface!=null || low.X>=delta.X+part.Max.X || high.X<=delta.X+part.Min.X ||
                            low.Y>=delta.Y+part.Max.Y || high.Y<=delta.Y+part.Min.Y)
                            continue;
                        var seat = new Vector2(0,-(low.Y+high.Y)/2);
                        if (vase.Model.ReferencePrototype == "RMCFlowerVase" &&
                            Vector2.DistanceSquared(delta,new Vector2(.291554f,-.229553f)) < .00002f*.00002f)
                        {
                            var target = vase.Position + CMU3DSpriteAppearance.RotateOffset(new Vector2(-.232542f,-.079192f),vase.Yaw);
                            foreach (var bloom in _surfaceProps)
                            {
                                if (!bloom.Exact || bloom.Model.ID != "CMU3DPlanetRMCHorizonFlower" ||
                                    Transform(bloom.Uid).ParentUid != parent || Vector2.DistanceSquared(target,bloom.Position) >= .00002f*.00002f ||
                                    MathF.Abs(MathF.IEEERemainder(bloom.Yaw-vase.Yaw,MathF.Tau)) > 1e-5f ||
                                    !_surfaceOffsets.TryGetValue(bloom.Uid,out var bloomOffset) || bloomOffset != Vector3.Zero)
                                    continue;
                                seat = new Vector2(6/64f,11/64f);
                                break;
                            }
                        }
                        var shift = CMU3DSpriteAppearance.RotateOffset(seat,vase.Yaw);
                        _surfaceOffsets[vase.Uid] = new Vector3(shift,0);
                        break;
                    }
                }
            }
        }
    }
}
