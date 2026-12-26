using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly record struct HatSite(Vector2 Pivot, SpriteComponent Sprite, string Model, bool Hat, bool Exact);
    private readonly Dictionary<EntityUid, HatSite> _hatSites = [];
    private bool _hasHeadwear;

    private static readonly Vector2[] HatSteps = (
        from i in Enumerable.Range(-26, 53)
        from j in Enumerable.Range(-26, 53)
        let distance = i * i + j * j
        where distance <= 26 * 26
        orderby distance, i, j
        select new Vector2(i, j) / 32).ToArray();

    private readonly record struct HatRect(Vector3 Low, Vector3 High, bool Unstable)
    {
        public bool Covers(Vector2 p, float margin) =>
            Low.X < p.X - margin && High.X > p.X + margin &&
            Low.Y < p.Y - margin && High.Y > p.Y + margin;

        public bool Hits(HatRect part, Vector2 d) =>
            Low.X < part.High.X + d.X - .00001f && High.X > part.Low.X + d.X + .00001f &&
            Low.Y < part.High.Y + d.Y - .00001f && High.Y > part.Low.Y + d.Y + .00001f;

        public static HatRect From(CMU3DSceneBox box, Vector2 origin, bool unstable = false)
        {
            var v = box.HalfSize;
            var c = MathF.Abs(MathF.Cos(box.Pitch));
            var s = MathF.Abs(MathF.Sin(box.Pitch));
            v = new(v.X * c + v.Z * s, v.Y, v.X * s + v.Z * c);
            c = MathF.Abs(MathF.Cos(box.Yaw));
            s = MathF.Abs(MathF.Sin(box.Yaw));
            v = new(v.X * c + v.Y * s, v.X * s + v.Y * c, v.Z);
            var center = box.Center - new Vector3(origin, 0);
            return new(center - v, center + v, unstable);
        }
    }

    private void SettleHeadwear()
    {
        if (!_hasHeadwear)
            return;

        var groups = new Dictionary<EntityUid, List<int>>();
        for (var i = 0; i < _boxes.Count; i++)
        {
            if (_boxes[i].Source is not { } uid || !_hatSites.ContainsKey(uid))
                continue;
            if (!groups.TryGetValue(uid, out var indices))
                groups.Add(uid, indices = []);
            indices.Add(i);
        }

        var pending = groups.Keys.Where(k => _hatSites[k].Hat).ToHashSet();
        if (groups.Keys.Any(uid => _hatSites[uid].Model is "CMU3DReduxRMCPowerCellHigh" or "CMU3DMapHeadwearRMCPowerCellHyperEmpty"))
            SettleTableItems(groups, pending, "CMU3DSteelTable", new()
            {
                ["CMU3DReduxRMCPowerCellHigh"] = new Vector2(-10,10)/32,
                ["CMU3DMapHeadwearRMCPowerCellHyperEmpty"] = new Vector2(-1,-5.5f)/32,
            });
        if (groups.Keys.Any(uid => _hatSites[uid].Model is "CMU3DHandCMWelderCloud" or "CMU3DMapHeadwearCMFireExtinguisherPortable"))
            SettleTableItems(groups, pending, "CMU3DPrisonTable", new()
            {
                ["CMU3DHandCMWelderCloud"] = new Vector2(9,-4)/32,
                ["CMU3DMapHeadwearCMFireExtinguisherPortable"] = new Vector2(-10,3)/32,
            });
        if (groups.Keys.Any(uid => _hatSites[uid].Model == "CMU3DSoroPrisonTable"))
            SettleWorkshopCases(groups, pending);
        if (pending.Any(uid => _hatSites[uid].Model.StartsWith("CMU3DMapTravelKit", StringComparison.Ordinal)))
            SettleStationRackPiles(groups, pending);
        foreach (var uid in pending.OrderBy(k => FlowerSortOrder(k, _hatSites[k].Sprite)).ToArray())
        {
            var pivot = _hatSites[uid].Pivot;
            var parent = Transform(uid).ParentUid;
            var medal = _hatSites[uid].Model.StartsWith("CMU3DMapHeadwearRMCMedal", StringComparison.Ordinal);
            var peers = new List<(string Model, CMU3DSceneBox Box)>();
            foreach (var (other, indices) in groups)
            {
                var site = _hatSites[other];
                var delta = Vector2.Abs(site.Pivot - pivot);
                // The memorial plinth extends 1.5 tiles from the anchor.
                var reach = medal && site.Model is ("CMU3DCMMemorialMaintainersDecorFinalCloud" or "CMU3DPlanetMemorialFlowerEdge") ? 2.6f : 1.4f;
                if (pending.Contains(other) || MathF.Max(delta.X, delta.Y) >= reach ||
                    Transform(other).ParentUid != parent)
                    continue;
                // Only the log bed and stones support loose items. The highest log ends
                // at .232 in every pose. All flame boxes extend above it.
                var top = site.Model == "CMU3DMapBurningCampfire"
                    ? indices.Min(i => _boxes[i].Center.Z - _boxes[i].HalfSize.Z) + .23201f
                    : float.PositiveInfinity;
                foreach (var i in indices)
                {
                    var box = _boxes[i];
                    if (box.Center.Z + box.HalfSize.Z <= top)
                        peers.Add((site.Model, box));
                }
            }
            var note = _hatSites[uid].Model == "CMU3DRMCSpaceCash100";
            // The requisition desk pile has already been fitted across its joined sections.
            if (note && peers.Any(p => p.Model == "CMU3DRequisitionDesk"))
            {
                pending.Remove(uid);
                continue;
            }
            var pouch = _hatSites[uid].Model.StartsWith("CMU3DMapTravelKitCMMREComponent", StringComparison.Ordinal);
            var margin = _hatSites[uid].Model == "CMU3DMapHeadwearFoodMeatSausageCooked" &&
                         peers.Any(p => p.Item1 == "CMU3DMapBurningCampfire") ? .125f : .019f;
            // CMU14 - an identical second scrap can rest on the first even when
            // no single crease is wide enough to qualify as furniture.
            const string scrap = "CMU3DMapHeadwearPaperScrap";
            if (_hatSites[uid].Model == scrap && peers.Any(p => p.Model == "CMU3DFilingCabinet") &&
                peers.Any(p => p.Model is "CMU3DPlanetRMCFlowerVase" or "CMU3DPlanetRMCFlowerVaseBlue"))
            {
                foreach (var (other, placed) in groups)
                {
                    if (pending.Contains(other) || _hatSites[other].Model != scrap ||
                        _hatSites[other].Pivot != pivot || Transform(other).ParentUid != parent ||
                        placed.Count != groups[uid].Count || _boxes[placed[0]].Yaw != _boxes[groups[uid][0]].Yaw)
                        continue;
                    var top = placed.Max(i => _boxes[i].Center.Z + _boxes[i].HalfSize.Z);
                    var bottom = placed.Min(i => _boxes[i].Center.Z - _boxes[i].HalfSize.Z);
                    if (bottom <= 0)
                        continue;
                    var rise = Vector3.UnitZ * (top - bottom + .002f);
                    var stack = placed.Select(i => HatRect.From(_boxes[i] with { Center = _boxes[i].Center + rise }, pivot)).ToArray();
                    if (peers.Any(p =>
                    {
                        var solid = HatRect.From(p.Box, pivot);
                        return solid.High.Z > top && stack.Any(part => solid.High.Z > part.Low.Z &&
                            solid.Low.Z < part.High.Z && solid.Hits(part, Vector2.Zero));
                    }))
                        continue;
                    for (var i = 0; i < placed.Count; i++)
                    {
                        var index = groups[uid][i];
                        _boxes[index] = _boxes[index] with { Center = _boxes[placed[i]].Center + rise };
                    }
                    pending.Remove(uid);
                    break;
                }
                if (!pending.Contains(uid))
                    continue;
            }
            FitHeadwear(_boxes, groups[uid], pivot, peers, _hatSites[uid].Model == "CMU3DMapUSMCDeskFlag",
                note || medal || !pouch && _hatSites[uid].Model.StartsWith("CMU3DMapTravelKit", StringComparison.Ordinal), pouch,
                note || medal || _hatSites[uid].Model.StartsWith("CMU3DMapTravelKitRMCSynthResetKey", StringComparison.Ordinal), medal, margin);
            pending.Remove(uid);
        }
    }

    private void SettleTableItems(Dictionary<EntityUid, List<int>> groups, HashSet<EntityUid> pending,
        string table, Dictionary<string, Vector2> seats)
    {
        var members = groups.Keys.Where(uid => _hatSites[uid].Exact && (_hatSites[uid].Model == table ||
            seats.ContainsKey(_hatSites[uid].Model) && Math.Cos(_transform.GetWorldRotation(uid).Theta) >= .99999999));
        foreach (var group in members.GroupBy(uid => (Transform(uid).ParentUid, _hatSites[uid].Pivot)))
        {
            if (!group.Any(uid => _hatSites[uid].Model == table) ||
                group.GroupBy(uid => _hatSites[uid].Model).Any(g => g.Count() > 1))
                continue;
            foreach (var uid in group)
            {
                var model = _hatSites[uid].Model;
                if (model == table)
                    continue;
                var seat = seats[model];
                _surfaceOffsets.TryGetValue(uid, out var previous);
                var delta = new Vector3(seat, .862f) - previous;
                foreach (var index in groups[uid])
                {
                    var box = _boxes[index];
                    _boxes[index] = box with { Center = box.Center + delta };
                }
                pending.Remove(uid);
            }
        }
    }

    private void SettleWorkshopCases(Dictionary<EntityUid, List<int>> groups, HashSet<EntityUid> pending)
    {
        const string bench = "CMU3DSoroPrisonTable";
        // Separate the four cases from the wall, rivets and one another. Keep
        // each bay fixed as cases are taken away or the front lid opens.
        var bays = new Dictionary<string, Vector2>
        {
            ["CMU3DMapTravelKitRMCToolboxEmergency"] = new(-.195f, -.274f),
            ["CMU3DUtilityRMCToolboxElectricalCloud"] = new(-.195f, .18f),
            ["CMU3DUtilityRMCToolboxMechanicalCloud"] = new(.42f, -.178f),
            ["CMU3DGreenMechanicalToolbox"] = new(.42f, .18f),
        };
        var members = groups.Keys.Where(uid => _hatSites[uid].Exact &&
            (_hatSites[uid].Model == bench || bays.ContainsKey(_hatSites[uid].Model) &&
             Math.Cos(_transform.GetWorldRotation(uid).Theta) >= .99999999));
        foreach (var pile in members.GroupBy(uid => (Transform(uid).ParentUid,
                     MathF.Floor(_hatSites[uid].Pivot.X), MathF.Floor(_hatSites[uid].Pivot.Y))))
        {
            if (pile.Count(uid => _hatSites[uid].Model == bench) != 1 ||
                pile.GroupBy(uid => _hatSites[uid].Model).Any(g => g.Count() > 1))
                continue;
            var pivot = _hatSites[pile.Single(uid => _hatSites[uid].Model == bench)].Pivot;
            foreach (var uid in pile)
            {
                var site = _hatSites[uid];
                if (!bays.TryGetValue(site.Model, out var bay))
                    continue;
                _surfaceOffsets.TryGetValue(uid, out var previous);
                var delta = new Vector3(pivot + bay - site.Pivot, .862f) - previous;
                foreach (var index in groups[uid])
                {
                    var box = _boxes[index];
                    _boxes[index] = box with { Center = box.Center + delta };
                }
                pending.Remove(uid);
            }
        }
    }

    private void SettleStationRackPiles(Dictionary<EntityUid, List<int>> groups, HashSet<EntityUid> pending)
    {
        const string rack = "CMU3DMapStationRack";
        const string parcel = "CMU3DMapTravelKitParcelWrap";
        const string camera = "CMU3DMapTravelKitTravelCamera";
        const string steel = "CMU3DMapCrateSheetPlasteel";
        const string paper = "CMU3DPaperSheet";
        var sites = groups.Keys.Where(uid =>
            _hatSites[uid].Model is (rack or parcel or camera or steel or paper) &&
            Math.Abs(_transform.GetWorldRotation(uid).Theta) < .0001);
        foreach (var pile in sites.GroupBy(uid => (Transform(uid).ParentUid, _hatSites[uid].Pivot)))
        {
            if (pile.Count(uid => _hatSites[uid].Model == rack) != 1)
                continue;
            var items = pile.Where(uid => _hatSites[uid].Model != rack)
                .OrderBy(uid => FlowerSortOrder(uid, _hatSites[uid].Sprite)).ToArray();
            var models = items.Select(uid => _hatSites[uid].Model).ToArray();
            if (models.Count(name => name == parcel) is 1 or 2 && models.Count(name => name == steel) <= 1 &&
                models.All(name => name is parcel or steel))
            {
                var height = .772f;
                foreach (var uid in items)
                {
                    Move(uid, new Vector3(0, 0, height));
                    height += _hatSites[uid].Model == parcel ? .113f : .022f;
                }
            }
            else if (models.Length is >= 1 and <= 4 && models[^1] == camera &&
                     models.Take(models.Length - 1).All(name => name == paper))
            {
                // Leave the lower paper lip just outside the shelf edge.
                // The camera clears both the upright and the raised corner.
                var sheets = items.Length - 1;
                for (var i = 0; i < sheets; i++)
                    Move(items[i], new Vector3(0, -.0445f, .768f + .016f * i));
                Move(items[^1], sheets == 0 ? new Vector3(.04f, -.07f, .772f) :
                    new Vector3(-.03515625f, -.1171875f, .783f + .016f * (sheets - 1)));
            }
        }

        void Move(EntityUid uid, Vector3 target)
        {
            _surfaceOffsets.TryGetValue(uid, out var previous);
            foreach (var index in groups[uid])
            {
                var box = _boxes[index];
                _boxes[index] = box with { Center = box.Center + target - previous };
            }
            pending.Remove(uid);
        }
    }

    // Mirrors headwear_placement.choose on the final visible boxes after surface offsets.
    internal static void FitHeadwear(List<CMU3DSceneBox> boxes, List<int> indices,
        Vector2 pivot, List<(string Model, CMU3DSceneBox Box)> peers, bool rigid = false, bool flat = false, bool pouch = false,
        bool device = false, bool medal = false, float margin = .019f)
    {
        var hat = indices.Select(i => HatRect.From(boxes[i], pivot)).ToArray();
        var height = hat.Min(p => p.Low.Z);
        if (MathF.Abs(height) < .00001f)
            height = 0;
        var mass = 0f;
        var center = Vector2.Zero;
        var low = new Vector3(float.PositiveInfinity);
        var high = new Vector3(float.NegativeInfinity);
        foreach (var part in hat)
        {
            low = Vector3.Min(low, part.Low);
            high = Vector3.Max(high, part.High);
            if (rigid && part.Low.Z > height + .00001f)
                continue;
            var size = part.High - part.Low;
            var w = size.X * size.Y * size.Z;
            var p = (part.High + part.Low) * .5f;
            center += new Vector2(p.X, p.Y) * w;
            mass += w;
        }
        if (mass <= 0)
            return;
        center /= mass;

        var bounds = new HatRect(low, high, false);
        List<HatRect>? grass = null;
        var solids = new List<HatRect>();
        var seat = false;
        foreach (var (model, box) in peers)
        {
            // Flexible ration packets drape over plank seams but slide off narrow utensils and drinks.
            var unstable = medal && model is ("CMU3DPlanetFoodPoppy" or "CMU3DPlanetRMCHorizonFlower" or
                "CMU3DMapStationDrinkDrinkGoldenCup" or "CMU3DCMMemorialMaintainersDecorFinalCloud" or
                "CMU3DPlanetMemorialFlowerEdge" or "CMU3DPlanetRMCFlowerVase") ||
                pouch && model is ("CMU3DWeyaWaterBottle" or "CMU3DBeerLiteCan" or "CMU3DRMCFork") ||
                model is "CMU3DPen" or "CMU3DMaterialLeisureRollingPinCloud" or
                "CMU3DMapSundryCMMetalFlask" or "CMU3DTakeawayCoffee" or "CMU3DMapDrinkMugBlack" ||
                model.StartsWith("CMU3DField", StringComparison.Ordinal);
            var rect = HatRect.From(box, pivot, unstable);
            if (height == 0 && !rigid && model.StartsWith("CMU3DPlanetSavedStrataGrass", StringComparison.Ordinal))
                (grass ??= []).Add(rect);
            if (height == 0 && rect.Covers(center, -.14f) && model is
                ("CMU3DFoldingChair" or "CMU3DWoodCouchEnd" or "CMU3DOfficeChairDark" or "CMU3DMapCMChairComfyDelta"))
                seat = true;
            // CMU14 - cabinet-mounted bouquets extend above the ordinary prop cutoff.
            // Keep the whole silhouette in the obstruction test for loose items.
            var vase = model is "CMU3DPlanetRMCFlowerVase" or "CMU3DPlanetRMCFlowerVaseBlue";
            if ((vase || rect.Low.Z < 1.7f) && rect.High.Z > height - .003f &&
                rect.Low.X < high.X + .82f && rect.High.X > low.X - .82f &&
                rect.Low.Y < high.Y + .82f && rect.High.Y > low.Y - .82f)
                solids.Add(rect);
        }
        // Ground clutter can sit under an overhang. Test all parts at the lower elevation.
        if (grass != null && !seat && grass.Any(tile => tile.Covers(center, 0)))
        {
            foreach (var step in HatSteps)
            {
                var floor = float.NegativeInfinity;
                foreach (var tile in grass)
                {
                    if (tile.Covers(center + step, .019f))
                        floor = MathF.Max(floor, tile.High.Z);
                }
                if (float.IsNegativeInfinity(floor))
                    continue;
                var dz = floor + .002f;
                var blocked = false;
                foreach (var solid in solids)
                {
                    if (solid.High.Z <= dz + .00001f || solid.Low.Z >= high.Z + dz - .00001f ||
                        !solid.Hits(bounds, step))
                        continue;
                    foreach (var part in hat)
                    {
                        if (solid.Low.Z >= part.High.Z + dz - .00001f || solid.High.Z <= part.Low.Z + dz + .00001f ||
                            !solid.Hits(part, step))
                            continue;
                        blocked = true;
                        break;
                    }
                    if (blocked)
                        break;
                }
                if (blocked)
                    continue;
                foreach (var i in indices)
                {
                    var box = boxes[i];
                    boxes[i] = box with { Center = box.Center + new Vector3(step, dz) };
                }
                return;
            }
        }
        solids.Sort((a, b) => b.High.Z.CompareTo(a.High.Z));
        foreach (var step in HatSteps)
        {
            var contact = 0;
            var roof = 0f;
            var landing = 0f;
            var stable = height == 0 && !seat;
            foreach (var solid in solids)
            {
                var top = solid.High.Z;
                if (top < roof - (flat ? .00001f : .01201f))
                    break;
                if (!solid.Hits(bounds, step))
                    continue;
                var hit = false;
                foreach (var part in hat)
                {
                    if (rigid && !(top <= height + .00001f && part.Low.Z <= height + .00001f ||
                        part.Low.Z < top - .00001f && part.High.Z > solid.Low.Z + .00001f))
                        continue;
                    if (!solid.Hits(part, step))
                        continue;
                    hit = true;
                    break;
                }
                if (!hit)
                    continue;
                if (rigid && top > height + .00001f || top > 1.80001f || seat && top > .80001f)
                {
                    stable = false;
                    break;
                }
                if (top > roof + .00001f)
                {
                    stable = false;
                    roof = top;
                }
                // A note or key can bridge several raised surfaces at the same height.
                // Require actual overlap under each quadrant of the rigid base at the same height.
                if (device && !solid.Unstable)
                {
                    foreach (var foot in hat)
                    {
                        if (foot.Low.Z > height + .00001f)
                            continue;
                        var left = MathF.Max(foot.Low.X, solid.Low.X - step.X);
                        var right = MathF.Min(foot.High.X, solid.High.X - step.X);
                        var bottom = MathF.Max(foot.Low.Y, solid.Low.Y - step.Y);
                        var upper = MathF.Min(foot.High.Y, solid.High.Y - step.Y);
                        if (left + .008f > right || bottom + .008f > upper)
                            continue;
                        if (left < center.X - .019f)
                        {
                            if (bottom < center.Y - .019f)
                                contact |= 1;
                            if (upper > center.Y + .019f)
                                contact |= 2;
                        }
                        if (right > center.X + .019f)
                        {
                            if (bottom < center.Y - .019f)
                                contact |= 4;
                            if (upper > center.Y + .019f)
                                contact |= 8;
                        }
                    }
                    if (contact != 15)
                        continue;
                    stable = true;
                    landing = top;
                    break;
                }
                if (!solid.Unstable && solid.Covers(center + step, margin))
                {
                    landing = top;
                    stable = true;
                    break;
                }
            }
            if (!stable || roof < height - .00301f || seat && roof <= .25f)
                continue;

            // Only the hem follows the grain of a table. Keep the crown surface intact.
            for (var j = 0; j < indices.Count; j++)
            {
                var top = landing;
                foreach (var solid in solids)
                {
                    if (solid.High.Z <= top + .00001f)
                        break;
                    if (solid.High.Z <= roof + .00001f && solid.Hits(hat[j], step))
                        top = solid.High.Z;
                }
                var box = boxes[indices[j]];
                var trim = (top - landing) * .5f;
                boxes[indices[j]] = box with
                {
                    Center = box.Center + new Vector3(step, landing + (landing > 0 ? .002f : 0) - height + trim),
                    HalfSize = box.HalfSize - Vector3.UnitZ * trim,
                };
            }
            return;
        }
    }
}
