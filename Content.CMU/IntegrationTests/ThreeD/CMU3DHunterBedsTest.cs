using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Prototypes;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterBedsTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task OffsetBedsBearOnFloorAndRaisedDeck()
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        var beds = new List<(NetEntity Entity, bool SameCell)>();
        CMU3DModelLibrary.Lease? library = null;
        EntityUid mapRoot = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(new ResPath("/Maps/CMU14/Ships/HunterShip/huntership.yml"),
                    out var map, out _, DeserializationOptions.Default with { InitializeMaps = true }));
                mapRoot = map!.Value.Owner;
                var floor = new HashSet<EntityCoordinates>();
                var savedBeds = new List<(NetEntity Entity, EntityCoordinates Coordinates)>();
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                while (entities.MoveNext(out var uid, out var meta, out var transform))
                {
                    if (transform.MapUid != mapRoot || meta.EntityPrototype?.ID is not { } id)
                        continue;
                    if (id == "CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile6North")
                        floor.Add(transform.Coordinates);
                    else if (id.StartsWith("CMUHunterShipPlacedCMBedAbedSouthOffset", StringComparison.Ordinal))
                        savedBeds.Add((SEntMan.GetNetEntity(uid), transform.Coordinates));
                }
                foreach (var bed in savedBeds)
                    beds.Add((bed.Entity, floor.Contains(bed.Coordinates)));
                Assert.That(beds.Count, Is.EqualTo(12));
                Assert.That(beds.Count(b => b.SameCell), Is.EqualTo(4));
                Server.PlayerMan.SetAttachedEntity(session, SSpawnAtPosition("MobHuman",
                    new EntityCoordinates(savedBeds[0].Coordinates.EntityId, new Vector2(45, 76))));
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            await Client.WaitAssertion(() =>
            {
                CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                var boxes = CMU3DLiveSceneTest.Snapshot((CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!);
                foreach (var (net, sameCell) in beds)
                {
                    var uid = CEntMan.GetEntity(net);
                    var solids = boxes.Where(b => b.Source == uid).ToArray();
                    var bearingHeight = sameCell ? .054f : 0f;
                    var feet = solids.Where(b => MathF.Abs(b.Center.Z-b.HalfSize.Z-bearingHeight) < .00001f).ToArray();
                    Assert.That(feet.Length, Is.EqualTo(2));
                    foreach (var foot in feet)
                    {
                        Assert.That(foot.HalfSize.X*2, Is.EqualTo(23/32f).Within(.00001f));
                        Assert.That(foot.Center.Z+foot.HalfSize.Z, Is.EqualTo(sameCell ? .057f : .054f).Within(.00001f));
                    }
                    Assert.That(solids.Any(b => MathF.Abs(b.Center.Z-b.HalfSize.Z-.054f) < .00001f));
                }
            });
        }
        finally
        {
            await Client.WaitPost(() =>
            {
                Client.System<CMU3DLiveSceneSystem>().Close();
                library?.Dispose();
            });
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
            if (mapRoot.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(mapRoot);
        }
    }

    [TestCase("huntership", 2)]
    [TestCase("huntership_lower", 7)]
    [TestCase("huntership_upper", 4)]
    public async Task SavedSheetsRestOnTheirOwnBeds(string name, int count)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        var targets = new List<(NetEntity Sheet, string SheetModel, NetEntity Bed, string BedModel, Vector2 Position)>();
        EntityUid mapRoot = default, grid = default, observer = default;
        CMU3DModelLibrary.Lease? library = null;
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(
                    new ResPath($"/Maps/CMU14/Ships/HunterShip/{name}.yml"), out var map, out _,
                    DeserializationOptions.Default with { InitializeMaps = true }));
                mapRoot = map!.Value.Owner;
                var beds = new Dictionary<EntityCoordinates, (NetEntity Entity, string Model)>();
                var sheets = new List<(EntityCoordinates Coordinates, NetEntity Entity, string Model)>();
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                const string prefix = "CMUHunterShipPlaced";
                while (entities.MoveNext(out var uid, out var meta, out var transform))
                {
                    if (transform.MapUid != mapRoot || meta.EntityPrototype?.ID is not { } id ||
                        !id.StartsWith(prefix, StringComparison.Ordinal))
                        continue;
                    var source = id[prefix.Length..];
                    if (source is "CMBedAbedSouth" or "CMBedBedSouth")
                        beds.Add(transform.Coordinates, (SEntMan.GetNetEntity(uid), "CMU3DHunterBerth" + source));
                    else if (source.StartsWith("BaseItemSheet", StringComparison.Ordinal))
                        sheets.Add((transform.Coordinates, SEntMan.GetNetEntity(uid), "CMU3DHunterBerth" + source));
                }
                foreach (var sheet in sheets)
                {
                    if (!beds.TryGetValue(sheet.Coordinates, out var bed))
                        continue;
                    grid = sheet.Coordinates.EntityId;
                    targets.Add((sheet.Entity, sheet.Model, bed.Entity, bed.Model, sheet.Coordinates.Position));
                }
                Assert.That(targets.Count, Is.EqualTo(count));
                observer = SSpawnAtPosition("MobHuman", new EntityCoordinates(grid, targets[0].Position));
                Server.PlayerMan.SetAttachedEntity(session, observer);
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            foreach (var target in targets)
            {
                await Server.WaitPost(() => Server.System<SharedTransformSystem>().SetCoordinates(observer,
                    new EntityCoordinates(grid, target.Position)));
                await RunTicksSync(10);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                    var view = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                    var scene = CMU3DLiveSceneTest.Snapshot(view);
                    var prototypes = Client.ResolveDependency<IPrototypeManager>();
                    foreach (var (net, id) in new[] { (target.Bed, target.BedModel), (target.Sheet, target.SheetModel) })
                    {
                        var uid = CEntMan.GetEntity(net);
                        var model = prototypes.Index<CMU3DModelPrototype>(id);
                        var boxes = scene.Where(box => box.Source == uid).ToArray();
                        Assert.That(boxes.Select(b => b.SurfaceIndex), Is.EquivalentTo(model.Parts.Select(p =>
                            p.Surface is { } surface ? prototypes.Index(surface).AtlasIndex : (ushort)0)), id);
                        var bottom = boxes.Min(b => b.Center.Z - b.HalfSize.Z);
                        Assert.That(bottom, Is.EqualTo(net == target.Sheet ? .432f : 0f).Within(.0001f), id);
                        if (net == target.Bed)
                        {
                            Assert.That(model.Parts.Count(p => p.Label is "rear bearing" or "front bearing"), Is.EqualTo(2));
                            var feet = boxes.Where(b => MathF.Abs(b.Center.Z - b.HalfSize.Z) < .00001f).ToArray();
                            Assert.That(feet.Length, Is.EqualTo(2), id);
                            Assert.That(feet.All(b => MathF.Abs(b.Center.Z + b.HalfSize.Z - .006f) < .00001f), id);
                        }
                    }
                });
            }
        }
        finally
        {
            await Client.WaitPost(() =>
            {
                Client.System<CMU3DLiveSceneSystem>().Close();
                library?.Dispose();
            });
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
            if (mapRoot.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(mapRoot);
        }
    }
}
