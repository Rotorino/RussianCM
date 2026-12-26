using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterSideMonitorsTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };


    [TestCase("huntership_lower", 8)]
    [TestCase("huntership_upper", 2)]
    public Task SavedMonitorsFaceTheAisle(string save, int expected) => CheckScreens(save, expected, false);

    [TestCase("huntership", 10)]
    [TestCase("huntership_lower", 2)]
    [TestCase("huntership_upper", 2)]
    public Task SavedTerminalPadsMeetTheWall(string save, int expected) => CheckScreens(save, expected, true);

    private async Task CheckScreens(string save, int expected, bool terminal)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid root = default;
        EntityUid observer = default;
        CMU3DModelLibrary.Lease? library = null;
        var items = new List<(NetEntity Net, EntityCoordinates Location, string State)>();
        var remaining = new List<(NetEntity Net, EntityCoordinates Location, string Model, bool East)>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(new ResPath($"/Maps/CMU14/Ships/HunterShip/{save}.yml"),
                    out var map,out _,DeserializationOptions.Default with { InitializeMaps = true }));
                root = map!.Value.Owner;
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent,TransformComponent>();
                while (entities.MoveNext(out var uid,out var meta,out var transform))
                {
                    if (transform.MapUid!=root || meta.EntityPrototype?.ID is not {} id)
                        continue;
                    if (terminal && id == "CMUHunterShipPlacedCMUYautjaCommunicatorCommunicatorSouthOffset5x4")
                        items.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "communicator"));
                    if (terminal && id == "CMUHunterShipPlacedCMUYautjaScrewdriverScrewdriverSouthOffset0xNeg4")
                        items.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "screwdriver"));
                    const string display = "CMUHunterShipPlacedCMUYautjaStructureYautjaMachinesSmallmonitor";
                    const string supply = "CMUHunterShipPlacedCMUYautjaHunterShuttleSupplyTerminal";
                    var prefix = terminal ? supply : display;
                    if (!id.StartsWith(prefix, StringComparison.Ordinal))
                        continue;
                    var suffix = id[prefix.Length..];
                    var east = suffix.StartsWith("EastOffset", StringComparison.Ordinal);
                    if (!east && !suffix.StartsWith("WestOffset", StringComparison.Ordinal))
                        continue;
                    // The two shuttle desk displays have a separate console base.
                    if (terminal && suffix is "EastOffset11x5" or "WestOffsetNeg11x4")
                        continue;
                    var model = terminal ? "CMU3DHunterSideTerminal" + suffix :
                        east ? "CMU3DHunterSideMonitorEast" : "CMU3DHunterSideMonitorWest";
                    remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, model, east));
                }
                Assert.That(remaining.Count, Is.EqualTo(expected));
                Assert.That(items.Count, Is.EqualTo(terminal && save == "huntership" ? 2 : 0));
                observer = SSpawnAtPosition("MobHuman", remaining[0].Location);
                Server.PlayerMan.SetAttachedEntity(session, observer);
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            while (remaining.Count > 0)
            {
                var center = remaining[0].Location;
                var group = remaining.Where(e => e.Location.EntityId == center.EntityId &&
                    Vector2.Distance(e.Location.Position, center.Position) <= 4).ToList();
                remaining.RemoveAll(group.Contains);
                await Server.WaitPost(() => Server.System<SharedTransformSystem>().SetCoordinates(observer, center));
                await RunTicksSync(12);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                    var view = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                    var snapshot = CMU3DLiveSceneTest.Snapshot(view);
                    foreach (var item in items.Where(i => group.Any(e => e.Location == i.Location)).ToArray())
                    {
                        var uid = CEntMan.GetEntity(item.Net);
                        var stock = CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(stock.AllLayers.Cast<SpriteComponent.Layer>().Single(l => l.Visible).State.Name,
                            Is.EqualTo(item.State));
                        var handProp = snapshot.Where(b => b.Source == uid).ToArray();
                        Assert.That(handProp.Any(b => b.SurfaceIndex != 0), Is.True, item.State);
                        Assert.That(handProp.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(.862f).Within(.00001f));
                        items.Remove(item);
                    }
                    foreach (var (net, _, name, east) in group)
                    {
                        var uid = CEntMan.GetEntity(net);
                        var stock = CEntMan.GetComponent<SpriteComponent>(uid);
                        Assert.That(stock.AllLayers.Cast<SpriteComponent.Layer>().Single(l => l.Visible).State.Name,
                            Is.EqualTo(terminal ? "terminal" : "smallmonitor"));
                        var model = CProtoMan.Index<CMU3DModelPrototype>(name);
                        var parts = snapshot.Where(b => b.Source == uid).ToArray();
                        Assert.That(parts.Length, Is.EqualTo(model.Parts.Count));
                        Assert.That(parts.Count(b => b.SurfaceIndex == 0), Is.EqualTo(terminal ? 1 : 0));
                        var wall = Client.System<SharedTransformSystem>().GetWorldPosition(uid).X - view.SceneOrigin.X +
                                   (east ? .522f : -.522f);
                        var back = east ? parts.Max(b => b.Center.X + b.HalfSize.X) : parts.Min(b => b.Center.X - b.HalfSize.X);
                        Assert.That(back, Is.EqualTo(wall).Within(.00001f));
                        Assert.That(parts.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(1.46f - (terminal ? 10.5f : 8.5f)/32).Within(.00001f));
                        Assert.That(parts.Max(b => b.Center.Z + b.HalfSize.Z), Is.EqualTo(1.46f+8.5f/32).Within(.00001f));
                    }
                });
            }
            Assert.That(items, Is.Empty);
        }
        finally
        {
            await Client.WaitPost(() =>
            {
                Client.System<CMU3DLiveSceneSystem>().Close();
                library?.Dispose();
            });
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
            if (root.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(root);
        }
    }
}
