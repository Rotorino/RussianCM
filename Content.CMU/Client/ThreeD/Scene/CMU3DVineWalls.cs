using System;
using System.Collections.Generic;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Lift selected vine art to admitted wall crowns and hang it down open sides.</summary>
internal sealed class CMU3DVineWalls
{
    private readonly Dictionary<EntityUid,Vector2> _walls = new();
    private readonly HashSet<EntityUid> _vines = new();

    private readonly Dictionary<EntityUid,(Vector2 Pivot, string Model)> _supports = new();

    private Dictionary<(int,int),(EntityUid Uid, string Model)>? _rails;

    private Dictionary<(int,int),(EntityUid Uid, bool Preserve)>? _beds;

    private Dictionary<(int,int),List<EntityUid>>? _patchHosts;

    private Dictionary<(int,int),(EntityUid Uid,string Model)>? _crowns;

    public void Add(EntityUid uid, CMU3DModelPrototype model, Vector2 pivot)
    {
        if (model.ID is "CMU3DPlanetTerrainCave" or "CMU3DPlanetTerrainJungle" or "CMU3DReinforcedStructuralWall"
            or "CMU3DSandstoneTempleStructuralWall" or "CMU3DSandstoneTempleRunedStructuralWall")
            _walls[uid] = pivot;
        else if (model.ID is "CMU3DColonyReinforcedWindow" or "CMU3DColonyReinforcedWindowFrame" or
                 "CMU3DDoorVariantsCMU3DSingleEngiDoor" or "CMU3DMapRMCTableHunter" or "CMU3DFieldRMCGrille" or
                 "CMU3DHybrisaFence" or "CMU3DColonyRMCBarricadeWoodWest" or "CMU3DColonyRMCBarricadeWoodEast" or
                 "CMU3DColonyRMCBarricadeWoodSouth" or "CMU3DFieldCMBarricadeMetalNorth")
            (_rails ??= new())[Cell(pivot)] = (uid, model.ID);
        else if (model.ID is "CMU3DMaterialRMCSandstoneDoorClosed" or "CMU3DPlatformSandstoneWest" or
                 "CMU3DColonyPlatformRMCPlatformSandstoneCornerSmall" or "CMU3DPlatformSandstoneNorth" or
                 "CMU3DPlatformStrataThree" or "CMU3DColonyRMCHunterStairsEast" or "CMU3DColonyRMCHunterStairsCornerEast")
            _supports[uid] = (pivot, model.ID);
        else if (model.ID is
                 "CMU3DFlowersbr1" or
                 "CMU3DFlowersbr2" or
                 "CMU3DFlowersbr3" or
                 "CMU3DFlowerspv1" or
                 "CMU3DFlowerspv2" or
                 "CMU3DFlowerspv3" or
                 "CMU3DFlowersy1" or
                 "CMU3DFlowersy4" or
                 "CMU3DPlanetRMCFlowersy2" or
                 "CMU3DRMCGrassc1" or
                 "CMU3DRMCGrassc4" or
                 "CMU3DRMCGrassd1" or
                 "CMU3DRMCGrassd2" or
                 "CMU3DRMCGrassd3" or
                 "CMU3DRMCGrasse1")
            (_beds ??= new())[Cell(pivot)] = (uid, false);
        else if (model.ID is "CMU3DHiveXenoTunnel" or
                 "CMU3DTallJungleGrassCorner" or "CMU3DTallJungleGrassCorner1" or
                 "CMU3DTallJungleGrassCorner2" or "CMU3DTallJungleGrassCorner3" or
                 "CMU3DTallJungleGrassSide" or "CMU3DTallJungleGrassSide1" or
                 "CMU3DTallJungleGrassSide2" or "CMU3DTallJungleGrassSide3")
            (_beds ??= new())[Cell(pivot)] = (uid, true);
        else if (model.ID is
                 "CMU3DComfyChairBlack" or "CMU3DMapRMCChairComfyAlien" or "CMU3DStorageRack" or
                 "CMU3DPlanetFernyBush01" or
                 "CMU3DPlanetFernyBush02" or
                 "CMU3DPlanetFernyBush03" or
                 "CMU3DPlanetRMCAlienBush1" or
                 "CMU3DPlanetRMCBushf1" or
                 "CMU3DPlanetRMCBushk2" or
                 "CMU3DRMCBushd3" or
                 "CMU3DRMCBushd4" or
                 "CMU3DRMCBushe1" or
                 "CMU3DRMCBushf2" or
                 "CMU3DRMCBushf3" or
                 "CMU3DRMCBushi1" or
                 "CMU3DRMCBushi2" or
                 "CMU3DRMCBushi4" or
                 "CMU3DRMCBushk3" or
                 "CMU3DRMCBushl2" or
                 "CMU3DRMCBushm4")
        {
            var cell = Cell(pivot);
            _patchHosts ??= new();
            if (!_patchHosts.TryGetValue(cell, out var hosts))
                _patchHosts[cell] = hosts = new List<EntityUid>();
            hosts.Add(uid);
        }
        else if (model.ID is "CMU3DPlanetRMCAlienTree01" or "CMU3DPlanetRMCFloraTreeSnow01" or "CMU3DTallFloodlight")
            (_crowns ??= new())[Cell(pivot)] = (uid,model.ID);
        else if (model.ReferenceRsi == "_RMC14/Objects/vines.rsi" && model.Parts.Count == 2)
            _vines.Add(uid);
    }

    private static (int X,int Y) Cell(Vector2 pos) =>
        ((int)MathF.Round(pos.X*1024),(int)MathF.Round(pos.Y*1024));

    public void Fit(List<CMU3DSceneBox> boxes, int limit, CMU3DSceneSurfaces? surfaces = null)
    {
        if (_vines.Count == 0)
            return;
        var tops = new Dictionary<(int,int),float>();
        foreach (var box in boxes)
        {
            if (box.Source is not {} source || !_walls.TryGetValue(source,out var position))
                continue;
            var cell = Cell(position);
            tops[cell] = Math.Max(tops.GetValueOrDefault(cell),box.Center.Z+box.AxisAlignedHalfSize.Z);
        }

        var groups = new Dictionary<(int,int),List<int>>();
        for (var i=0; i+1<boxes.Count; i++)
        {
            var stem = boxes[i];
            if (stem.Source is not {} uid || !_vines.Contains(uid) || boxes[i+1].Source!=uid ||
                stem.SurfaceIndex is < 36681 or > 36698 || boxes[i+1].SurfaceIndex != stem.SurfaceIndex+1 ||
                Math.Abs(MathF.Sin(stem.Yaw*2))>.00002f)
                continue;
            var cell = Cell(new Vector2(stem.Center.X,stem.Center.Y));
            if (!groups.TryGetValue(cell,out var list))
                groups[cell] = list = new List<int>();
            list.Add(i++);
        }
        var trailing = new CMU3DSceneBox[4];
        foreach (var (cell,list) in groups)
        {
            if (!tops.TryGetValue(cell,out var top) && list.Count==1)
            {
                if (_supports.Count > 0)
                    FitSupport(boxes, list[0], cell, limit);
                continue;
            }
            list.Sort((a,b)=>boxes[a].Source!.Value.CompareTo(boxes[b].Source!.Value));
            var height = 0f;
            foreach (var i in list)
                height = Math.Max(height,2*(boxes[i].HalfSize.Z+boxes[i+1].HalfSize.Z));
            var step = height/list.Count;
            for (var rank=0; rank<list.Count; rank++)
            {
                var i = list[rank];
                var stem = boxes[i];
                var crown = boxes[i+1];
                var floor = stem.Center.Z-stem.HalfSize.Z-.012f;
                var onWall = top-floor >= 1;
                var scale = (step-(list.Count > 1 ? .002f : 0))/(2*(stem.HalfSize.Z+crown.HalfSize.Z));
                var low = (onWall ? top+.002f : floor+.012f)+rank*step;
                var pivot = new Vector2(stem.Center.X,stem.Center.Y);
                for (var j=i; j<=i+1; j++)
                {
                    var part = boxes[j];
                    var half = part.HalfSize.Z*scale;
                    boxes[j] = part with
                    {
                        Center = new Vector3(pivot,low+half),
                        HalfSize = new Vector3(part.HalfSize.X,part.HalfSize.Y,half)
                    };
                    low += 2*half;
                }
                if (!onWall)
                    continue;
                var count = 0;
                for (var face=0; face<4; face++)
                {
                    var yaw = stem.Yaw + face*MathF.PI/2;
                    var direction = new Vector2(MathF.Round(MathF.Sin(yaw)), -MathF.Round(MathF.Cos(yaw)));
                    if (tops.GetValueOrDefault(Cell(pivot+direction)) >= top-1)
                        continue;
                    trailing[count++] = stem with
                    {
                        Center = new Vector3(pivot+direction*(.503f+.005f*rank),top-.5f),
                        HalfSize = new Vector3(.5f,.002f,.5f),
                        SurfaceAxis = CMU3DSurfaceAxis.XZ,
                        Yaw = yaw
                    };
                }
                if (boxes.Count+count<=limit)
                    for (var j=0; j<count; j++)
                        boxes.Add(trailing[j]);
            }
        }
        if (_crowns != null)
        {
            foreach (var (cell, host) in _crowns)
                if (groups.TryGetValue(cell, out var list) && list.Count == 1)
                    FitCrown(boxes, list[0], host.Uid, host.Model, limit, surfaces);
        }
        if (_patchHosts != null)
        {
            foreach (var (cell, hosts) in _patchHosts)
                if (groups.TryGetValue(cell, out var list) && !tops.ContainsKey(cell) &&
                    _beds?.ContainsKey(cell) != true && _rails?.ContainsKey(cell) != true)
                    FitPatches(boxes, hosts, list, limit, surfaces);
        }
        if (_rails != null)
        {
            foreach (var (cell, rail) in _rails)
            {
                if (groups.TryGetValue(cell, out var list) && !tops.ContainsKey(cell))
                    FitRail(boxes, list, rail.Uid, rail.Model, limit, surfaces);
            }
        }
        // Keep the rail and shrub masks ahead of optional bed detail.
        if (_beds != null)
        {
            foreach (var (cell, list) in groups)
            {
                if (_beds.TryGetValue(cell, out var bed) && !tops.ContainsKey(cell) &&
                    _rails?.ContainsKey(cell) != true)
                    FitBed(boxes, bed.Uid, bed.Preserve, list, limit, surfaces);
            }
        }
    }

    // Split only after the original layer ordering has been applied. Keep each
    // outer strip at ground height and move the common center above the frame.
    private static void FitRail(List<CMU3DSceneBox> boxes, List<int> layers, EntityUid host, string model, int limit, CMU3DSceneSurfaces? surfaces)
    {
        var table = model == "CMU3DMapRMCTableHunter";
        var edge = model is "CMU3DColonyRMCBarricadeWoodWest" or "CMU3DColonyRMCBarricadeWoodEast" or
            "CMU3DColonyRMCBarricadeWoodSouth" or "CMU3DFieldCMBarricadeMetalNorth";
        const int bands = 3;
        if (!table && !edge && model != "CMU3DHybrisaFence" && boxes.Count + layers.Count*2*(bands-1) > limit)
            return;
        var baseStem = boxes[layers[0]];
        var pivot = new Vector2(baseStem.Center.X, baseStem.Center.Y);
        var floor = baseStem.Center.Z-baseStem.HalfSize.Z-.012f;
        var bounds = Vector2.Zero;
        var offset = Vector2.Zero;
        var crown = float.NegativeInfinity;
        var count = 0;
        foreach (var box in boxes)
        {
            if (box.Source != host)
                continue;
            var half = box.AxisAlignedHalfSize;
            var delta = new Vector2(box.Center.X, box.Center.Y) - pivot;
            offset += delta;
            bounds = Vector2.Max(bounds, Vector2.Abs(delta) + new Vector2(half.X, half.Y));
            crown = Math.Max(crown, box.Center.Z+half.Z);
            count++;
        }

        var rise = crown-floor-.010f;
        if (rise <= 0)
            return;
        var alongX = bounds.X < bounds.Y;
        var width = Math.Min(bounds.X, bounds.Y);
        var first = alongX ? 35523 : 35226;
        var raised = 1;
        if (edge)
        {
            if (Math.Abs(width-.45f) > .001f)
                return;
            raised = (alongX ? offset.X : offset.Y) > 0 ? 1 : 0;
        }
        else if (model == "CMU3DHybrisaFence")
        {
            if (alongX || Math.Abs(width-.08f) > .001f)
                return;
            width = .09375f;
        }
        else if (model == "CMU3DDoorVariantsCMU3DSingleEngiDoor")
        {
            if (count != 55 || Math.Abs(width-.193f) > .001f)
                return;
            first = alongX ? 31934 : 29937;
        }
        else if (model == "CMU3DFieldRMCGrille")
        {
            if (alongX || Math.Abs(width-.045f) > .001f)
                return;
            first = 29637-18;
        }
        else if (!table && Math.Abs(width-.166f) > .001f)
            return;

        foreach (var i in layers)
        {
            if (MathF.Cos(boxes[i].Yaw) < .99999f ||
                (model == "CMU3DFieldRMCGrille" && boxes[i].SurfaceIndex < 36687))
                return;
        }
        if (edge || model == "CMU3DHybrisaFence")
        {
            Span<float> lifts = new float[1024];
            for (var y=0; y<32; y++)
            for (var x=0; x<32; x++)
            {
                var column = alongX ? x : 31-y;
                var onTop = edge ? (raised == 0 ? column < 7 : column >= 25) : column is >= 13 and < 19;
                lifts[32*y+x] = onTop ? rise : 0;
            }
            foreach (var i in layers)
                FitRuns(boxes, i, surfaces, limit, lifts);
            return;
        }
        foreach (var i in layers)
        {
            for (var j = i; j <= i+1; j++)
            {
                var part = boxes[j];
                if (table)
                {
                    boxes[j] = part with { Center = part.Center + Vector3.UnitZ*rise };
                    continue;
                }
                for (var n = 0; n < bands; n++)
                {
                    var size = n == 1 ? width : (.5f-width)*.5f;
                    var delta = (n-1)*(.5f+width)*.5f;
                    var shift = (alongX ? Vector3.UnitX : Vector3.UnitY)*delta;
                    var piece = part with
                    {
                        Center = part.Center + shift + (n == raised ? Vector3.UnitZ*rise : Vector3.Zero),
                        HalfSize = new Vector3(alongX ? size : .5f, alongX ? .5f : size, part.HalfSize.Z),
                        SurfaceIndex = (ushort)(first+bands*(part.SurfaceIndex-36681)+n)
                    };
                    if (n == 0)
                        boxes[j] = piece;
                    else
                        boxes.Add(piece);
                }
            }
        }
    }

    private void FitSupport(List<CMU3DSceneBox> boxes, int index, (int,int) cell, int limit)
    {
        var stem = boxes[index];
        var leaf = boxes[index+1];
        if (stem.SurfaceIndex is >= 36687 and <= 36697 && MathF.Cos(stem.Yaw) > .99999f &&
            FitTreads(boxes, index, cell, limit))
            return;
        var floor = stem.Center.Z - stem.HalfSize.Z - .012f;
        foreach (var (uid, support) in _supports)
        {
            if (Cell(support.Pivot) != cell)
                continue;
            var door = support.Model == "CMU3DMaterialRMCSandstoneDoorClosed";
            var corner = support.Model == "CMU3DColonyPlatformRMCPlatformSandstoneCornerSmall";
            var count = 0;
            var top = float.NegativeInfinity;
            var yaw = 0f;
            foreach (var box in boxes)
            {
                if (box.Source != uid)
                    continue;
                if (door && Math.Abs(box.HalfSize.Y - .16f) > .001f)
                    return;
                yaw = box.Yaw;
                top = Math.Max(top, box.Center.Z + box.HalfSize.Z);
                count++;
            }

            var pieces = door || corner ? 3 : 2;
            if (count != (door ? 8 : 2) || boxes.Count + 2*(pieces-1) > limit ||
                top <= floor || Math.Abs(MathF.Sin((yaw-stem.Yaw)*2)) > .00002f)
                return;
            if (!door && (stem.SurfaceIndex != 36685 || MathF.Cos(stem.Yaw) < .99999f ||
                          MathF.Sin(yaw) > -.99999f))
                return;

            // The middle ten pixels cross the closed door. Outside strips stay rooted.
            var alongX = Math.Abs(MathF.Sin(yaw-stem.Yaw)) > .5f;
            var rotation = Matrix3x2.CreateRotation(stem.Yaw);
            for (var layer = 0; layer < 2; layer++)
            {
                var original = layer == 0 ? stem : leaf;
                var first = door
                    ? (alongX ? 35523 : 35226) + 3*(original.SurfaceIndex-36681)
                    : 35577 + 5*layer + (corner ? 0 : 3);
                for (var n = 0; n < pieces; n++)
                {
                    var low = new Vector2(-.5f);
                    var high = new Vector2(.5f);
                    if (door)
                    {
                        var a = n == 0 ? -.5f : n == 1 ? -.16f : .16f;
                        var b = n == 0 ? -.16f : n == 1 ? .16f : .5f;
                        if (alongX) { low.X = a; high.X = b; }
                        else { low.Y = a; high.Y = b; }
                    }
                    else if (corner)
                    {
                        if (n < 2) low.Y = .28125f;
                        else high.Y = .28125f;
                        if (n == 0) low.X = .28125f;
                        if (n == 1) high.X = .28125f;
                    }
                    else if (n == 0)
                        high.X = -.28125f;
                    else
                        low.X = -.28125f;
                    var shift = n == (door ? 1 : 0) ? top-floor-.010f : 0;
                    var piece = original with
                    {
                        Center = original.Center + new Vector3(Vector2.Transform((low+high)*.5f, rotation), shift),
                        HalfSize = new Vector3((high-low)*.5f, original.HalfSize.Z),
                        SurfaceIndex = (ushort)(first+n)
                    };
                    if (n == 0)
                        boxes[index+layer] = piece;
                    else
                        boxes.Add(piece);
                }
            }
            return;
        }
    }

    // Corresponding top-left source rectangles are authored by planet_vine_walls.py.
    private static readonly (int Left, int Top, int Right, int Bottom)[] TreadCrops =
    [
        (0,0,8,32), (8,0,16,32), (16,0,24,32), (24,0,32,32),
        (0,0,7,16), (7,0,32,14), (7,14,24,16), (24,14,32,32),
        (0,16,16,24), (0,24,8,32), (8,24,16,32), (16,16,24,32),
        (0,0,32,7), (0,7,32,32),
        (0,0,6,32), (6,0,32,32), (26,0,32,32), (0,0,26,32)
    ];

    private bool FitTreads(List<CMU3DSceneBox> boxes, int index, (int,int) cell, int limit)
    {
        var flags = 0;
        var supports = new List<CMU3DSceneBox>();
        foreach (var box in boxes)
        {
            if (box.Source is not {} uid || !_supports.TryGetValue(uid, out var host) || Cell(host.Pivot) != cell)
                continue;
            var direction = (int)MathF.Round(box.Yaw / (MathF.PI / 2)) & 3;
            if (Math.Abs(MathF.Sin(box.Yaw*2)) > .00002f)
                return false;
            flags |= (host.Model, direction) switch
            {
                ("CMU3DColonyRMCHunterStairsEast", 0) => 1,
                ("CMU3DColonyPlatformRMCPlatformSandstoneCornerSmall", 0) => 2,
                ("CMU3DColonyRMCHunterStairsCornerEast", 0) => 4,
                ("CMU3DPlatformSandstoneWest", 3) => 8,
                ("CMU3DPlatformSandstoneNorth", 2) => 16,
                ("CMU3DPlatformStrataThree", 3) => 32,
                ("CMU3DPlatformStrataThree", 1) => 64,
                _ => 128
            };
            supports.Add(box);
        }

        var (start, end) = flags switch { 3 => (0,4), 12 => (4,12), 16 => (12,14), 32 => (14,16), 64 => (16,18), _ => (0,0) };
        if (end == 0)
            return false;
        if (boxes.Count + 2*(end-start-1) > limit)
            return true;
        var stem = boxes[index];
        var crown = boxes[index+1];
        var floor = stem.Center.Z - stem.HalfSize.Z - .012f;
        var pivot = new Vector2(stem.Center.X, stem.Center.Y);
        for (var n = start; n < end; n++)
        {
            var (left, top, right, bottom) = TreadCrops[n];
            var center = pivot + new Vector2((left+right)/64f-.5f, .5f-(top+bottom)/64f);
            var height = floor;
            foreach (var support in supports)
            {
                var half = support.AxisAlignedHalfSize;
                if (n is 14 or 16 ||
                    Math.Abs(center.X-support.Center.X) <= half.X && Math.Abs(center.Y-support.Center.Y) <= half.Y)
                    height = Math.Max(height, support.Center.Z+half.Z);
            }
            var shift = Math.Max(0, height-floor-.010f);
            for (var j = 0; j < 2; j++)
            {
                var part = j == 0 ? stem : crown;
                var layer = part.SurfaceIndex-36687;
                var first = (layer/4) switch { 0 => 35829, 1 => 29730, _ => 35131 };
                var crop = part with
                {
                    Center = new Vector3(center, part.Center.Z + shift),
                    HalfSize = new Vector3((right-left)/64f, (bottom-top)/64f, part.HalfSize.Z),
                    SurfaceIndex = (ushort)(n >= 14 ? 29832 + 4*layer + n-14 : first + 14*(layer%4) + n)
                };
                if (n == start)
                    boxes[index+j] = crop;
                else
                    boxes.Add(crop);
            }
        }
        return true;
    }

    // The source draws vines over low groundcover. Keep the same X/Y profile,
    // with enough relief for the flower heads and a separate raised vine layer.
    private static void FitBed(List<CMU3DSceneBox> boxes, EntityUid bed, bool preserve, List<int> layers,
        int limit, CMU3DSceneSurfaces? surfaces)
    {
        var stem = boxes[layers[0]];
        var floor = stem.Center.Z-stem.HalfSize.Z-.012f;
        var bottom = float.PositiveInfinity;
        var top = float.NegativeInfinity;
        foreach (var part in boxes)
        {
            if (part.Source != bed)
                continue;
            bottom = Math.Min(bottom, part.Center.Z-part.HalfSize.Z);
            var height = part.HalfSize.Z;
            if (preserve && part.Pitch != 0)
            {
                var x = MathF.Sin(part.Pitch)*part.HalfSize.X;
                var z = MathF.Cos(part.Pitch)*part.HalfSize.Z;
                height = part.Shape == CMU3DPartShape.Ellipsoid
                    ? MathF.Sqrt(x*x+z*z)
                    : Math.Abs(x)+Math.Abs(z);
            }
            top = Math.Max(top, part.Center.Z+height);
        }
        if (Math.Abs(bottom-floor) > .002f || top-floor <= .09f || top-floor > (preserve ? 1f : .5f))
            return;

        // Bridge the original grass tips or tunnel rim without resizing the support.
        var lift = preserve ? top-floor-.008f : .082f;
        var scale = .09f/(top-floor);
        for (var i = 0; !preserve && i < boxes.Count; i++)
        {
            var part = boxes[i];
            if (part.Source != bed || part.Center.Z+part.HalfSize.Z-floor <= .015f)
                continue;
            var half = Math.Max(.001f, part.HalfSize.Z*scale);
            var high = floor + (part.Center.Z+part.HalfSize.Z-floor)*scale;
            boxes[i] = part with
            {
                Center = new Vector3(part.Center.X, part.Center.Y, high-half),
                HalfSize = new Vector3(part.HalfSize.X, part.HalfSize.Y, half)
            };
        }
        foreach (var i in layers)
        {
            for (var j = i; j <= i+1; j++)
                boxes[j] = boxes[j] with { Center = boxes[j].Center + Vector3.UnitZ*lift };
        }

        foreach (var i in layers)
            FitRuns(boxes, i, surfaces, limit, default);
    }

    private static void FitPatches(List<CMU3DSceneBox> boxes, List<EntityUid> hosts, List<int> layers, int limit, CMU3DSceneSurfaces? surfaces)
    {
        var stem = boxes[layers[0]];
        var floor = stem.Center.Z-stem.HalfSize.Z-.012f;
        var tops = new float[16];
        var found = false;
        foreach (var part in boxes)
        {
            if (part.Source is not {} uid || !hosts.Contains(uid))
                continue;
            found = true;
            var half = part.AxisAlignedHalfSize;
            var delta = part.Center-stem.Center;
            for (var k=0; k<16; k++)
            {
                var x = (k%4-1.5f)/4;
                var y = (1.5f-k/4)/4;
                if (Math.Abs(delta.X-x)<half.X+.126f && Math.Abs(delta.Y-y)<half.Y+.126f)
                    tops[k] = Math.Max(tops[k], part.Center.Z+half.Z-floor-.008f);
            }
        }
        if (!found)
            return;
        Span<float> lifts = new float[1024];
        foreach (var i in layers)
        {
            var c = (int)MathF.Round(MathF.Cos(boxes[i].Yaw));
            var s = (int)MathF.Round(MathF.Sin(boxes[i].Yaw));
            for (var y=0; y<32; y++)
            for (var x=0; x<32; x++)
            {
                var u = 2*(x/8)-3;
                var v = 3-2*(y/8);
                lifts[32*y+x] = tops[(3-s*u-c*v)/2*4 + (c*u-s*v+3)/2];
            }
            FitRuns(boxes, i, surfaces, limit, lifts);
        }
    }

    // Source pixel bounds on the authored host footprints. Right and bottom are exclusive.
    private static readonly (int Left,int Right,int Top,int Bottom,float Height)[] TreeBands =
    [
        (10, 27, 12, 14, 0.21875f),
        (4, 18, 14, 17, 1.3125f),
        (18, 27, 14, 16, 0.21875f),
        (18, 28, 16, 17, 0.875f),
        (4, 17, 17, 19, 1.3125f),
        (17, 25, 17, 19, 1.75f),
        (25, 28, 17, 20, 0.875f),
        (4, 14, 19, 20, 1.3125f),
        (14, 25, 19, 21, 1.75f),
        (4, 6, 20, 21, 1.3125f),
        (6, 10, 20, 21, 1.75f),
        (10, 14, 20, 21, 1.3125f),
        (25, 27, 20, 21, 0.875f),
        (27, 30, 20, 21, 1.75f),
        (1, 6, 21, 23, 1.3125f),
        (6, 30, 21, 22, 1.75f),
        (30, 31, 21, 23, 0.21875f),
        (6, 29, 22, 23, 1.75f),
        (29, 30, 22, 23, 1.3125f),
    ];
    private static readonly (int Left,int Right,int Top,int Bottom,float Height)[] LightBands =
    [
        (3, 7, 12, 14, 0.13f),
        (7, 25, 12, 20, 2.95f),
        (25, 29, 12, 14, 0.13f),
        (3, 6, 14, 15, 0.13f),
        (6, 7, 14, 17, 2.75f),
        (25, 26, 14, 17, 2.75f),
        (26, 29, 14, 15, 0.13f),
        (9, 23, 20, 21, 2.75f),
        (10, 15, 21, 22, 2.75f),
        (15, 17, 21, 26, 0.13f),
        (17, 22, 21, 22, 2.75f),
        (14, 18, 26, 29, 0.13f),
    ];

    private static readonly (int Left,int Right,int Top,int Bottom,float Height)[] SnowBands =
    [
        (11, 21, 18, 21, 0.96875f),
        (21, 23, 18, 19, 0.34375f),
        (21, 22, 19, 23, 0.84375f),
        (22, 23, 19, 23, 0.34375f),
        (11, 13, 21, 23, 0.96875f),
        (13, 18, 21, 23, 1.5f),
        (18, 21, 21, 23, 1.34375f),
        (4, 8, 22, 23, 1.75f),
        (23, 27, 22, 23, 1.6875f),
        (0, 23, 23, 25, 1.84375f),
        (23, 32, 23, 25, 1.78125f),
    ];

    private static void FitCrown(List<CMU3DSceneBox> boxes, int index, EntityUid host, string model, int limit, CMU3DSceneSurfaces? surfaces)
    {
        var (bands, expectedParts) = model switch
        {
            "CMU3DPlanetRMCAlienTree01" => (TreeBands, 22),
            "CMU3DPlanetRMCFloraTreeSnow01" => (SnowBands, 23),
            _ => (LightBands, 45)
        };
        var stem = boxes[index];
        if (MathF.Cos(stem.Yaw)<.99999f ||
            stem.SurfaceIndex>36697)
            return;

        // Use only the authored pose. A clipped or rotated host cannot use its saved footprint.
        var count = 0;
        var floor = float.PositiveInfinity;
        foreach (var part in boxes)
        {
            if (part.Source != host)
                continue;
            if (MathF.Cos(part.Yaw)<.99999f)
                return;
            floor = Math.Min(floor,part.Center.Z-part.HalfSize.Z);
            count++;
        }
        if (count != expectedParts)
            return;
        var baseHeight = stem.Center.Z-stem.HalfSize.Z;
        Span<float> lifts = new float[1024];
        foreach (var (left,right,top,bottom,height) in bands)
        {
            for (var y=top; y<bottom; y++)
                lifts.Slice(32*y+left, right-left).Fill(Math.Max(0,floor+height+.004f-baseHeight));
        }
        FitRuns(boxes, index, surfaces, limit, lifts);
    }

    // Reserve the original two indices. Under pressure keep a complete, elevated
    // pair of source masks instead of publishing a partial set of runs.
    private static void FitRuns(List<CMU3DSceneBox> boxes, int i, CMU3DSceneSurfaces? surfaces,
        int limit, ReadOnlySpan<float> lifts)
    {
        var start = boxes.Count;
        if (surfaces != null && AppendRuns(boxes, boxes[i], surfaces, lifts, limit-start+2))
        {
            var middle = boxes.Count;
            if (middle > start && AppendRuns(boxes, boxes[i+1], surfaces, lifts, limit-middle+2)
                && boxes.Count > middle)
            {
                boxes[i] = boxes[middle-1];
                boxes[i+1] = boxes[^1];
                boxes.RemoveAt(boxes.Count-1);
                boxes.RemoveAt(middle-1);
                return;
            }
        }
        boxes.RemoveRange(start, boxes.Count-start);
        var rise = 0f;
        foreach (var lift in lifts)
            rise = Math.Max(rise, lift);
        if (rise > 0)
            for (var j=i; j<=i+1; j++)
                boxes[j] = boxes[j] with { Center = boxes[j].Center + Vector3.UnitZ*rise };
    }

    private static bool AppendRuns(List<CMU3DSceneBox> boxes, CMU3DSceneBox part,
        CMU3DSceneSurfaces surfaces, ReadOnlySpan<float> lifts, int remaining)
    {
        const int size = 32;
        var c = MathF.Round(MathF.Cos(part.Yaw));
        var s = MathF.Round(MathF.Sin(part.Yaw));
        for (var y=0; y<size; y++)
        {
            var x = 0;
            while (x < size)
            {
                var color = surfaces.Sample(part.SurfaceIndex,new Vector2((x+.5f)/size,(y+.5f)/size));
                var lift = lifts.IsEmpty ? 0 : lifts[size*y+x];
                var left = x++;
                while (x < size && (lifts.IsEmpty || lifts[size*y+x] == lift) &&
                       surfaces.Sample(part.SurfaceIndex,
                           new Vector2((x+.5f)/size,(y+.5f)/size)).Equals(color))
                    x++;
                if (color.A == 0)
                    continue;
                if (color.A != 255 || remaining-- <= 0)
                    return false;
                var u = (left+x-size)/64f;
                var v = (size-2*y-1)/64f;
                boxes.Add(part with
                {
                    Center = part.Center + new Vector3(c*u-s*v,s*u+c*v,lift),
                    HalfSize = new Vector3((x-left)/64f,1/64f,part.HalfSize.Z),
                    SurfaceIndex = 0,
                    Color = new Robust.Shared.Maths.Color(color.R,color.G,color.B,color.A) * part.Color
                });
            }
        }
        return true;
    }
}
