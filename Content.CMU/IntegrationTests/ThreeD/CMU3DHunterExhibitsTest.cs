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
using Robust.Shared.Prototypes;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterExhibitsTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };


    [Test]
    public Task SavedWorktopsAndShelves() => CheckDisplays("huntership", 10, true);

    [TestCase("huntership", 10)]
    [TestCase("huntership_lower", 4)]
    [TestCase("huntership_upper", 2)]
    public Task SavedExhibitsHaveTheStockFramesAndSupport(string save, int expected) =>
        CheckDisplays(save, expected, false);

    private async Task CheckDisplays(string save, int expected, bool worktops)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid root = default;
        EntityUid observer = default;
        CMU3DModelLibrary.Lease? library = null;
        var remaining = new List<(NetEntity Net, EntityCoordinates Location, string Model, float Bottom)>();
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
                    if (worktops)
                    {
                        const string rag = "CMUHunterShipPlacedCMUYautjaPolishingRagPolishingRagSouth";
                        const string belt = "CMUHunterShipPlacedCMUYautjaToolbeltFilledUtilitybeltPredSouth";
                        if (!id.StartsWith(rag, StringComparison.Ordinal) && !id.StartsWith(belt, StringComparison.Ordinal))
                            continue;
                        var height = (id, transform.LocalPosition.X, transform.LocalPosition.Y) switch
                        {
                            (rag, 32.5f, 37.5f) => .86025f,
                            (rag, 57.5f, 40.5f) => .752f,
                            (rag + "Offset4x3", _, _) => .8145f,
                            (rag + "Offset9x0", 32.5f, _) => .906f,
                            (rag + "Offset9x0", 57.5f, _) => .8145f,
                            (belt, _, _) => .89775f,
                            (belt + "Offset0x11", 67.5f, _) => .8145f,
                            _ => .862f
                        };
                        remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, "CMU3DHunterShelf" + id, height));
                        continue;
                    }
                    const string prefix = "CMUHunterShipPlacedCMUYautjaStructureYautjaMachines";
                    if (!id.StartsWith(prefix, StringComparison.Ordinal))
                        continue;
                    var suffix = id[prefix.Length..];
                    if (!suffix.StartsWith("GlobeSouth", StringComparison.Ordinal) &&
                        !suffix.StartsWith("TankHuggerSouth", StringComparison.Ordinal) &&
                        suffix != "VatSouth")
                        continue;
                    var raised = suffix == "VatSouth" && transform.LocalPosition == new Vector2(67.5f, 45.5f);
                    var name = "CMU3DHunterExhibit" + suffix + (raised ? "RaisedDeck" : "");
                    var bottom = raised ? .054f : suffix == "GlobeSouthOffset0xNeg10" ? .862f : 0f;
                    if (save == "huntership_upper" && suffix == "GlobeSouth")
                    {
                        var west = transform.LocalPosition == new Vector2(42.5f, 54.5f);
                        name += west ? "WestPair" : "EastPlain";
                        bottom = west ? .003f : 0f;
                    }
                    remaining.Add((SEntMan.GetNetEntity(uid), transform.Coordinates, name, bottom));
                }
                Assert.That(remaining.Count, Is.EqualTo(expected));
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
                    foreach (var (net, _, name, bottom) in group)
                    {
                        var uid = CEntMan.GetEntity(net);
                        var model = CProtoMan.Index(new ProtoId<CMU3DModelPrototype>(name));
                        var stock = CEntMan.GetComponent<SpriteComponent>(uid);
                        var layer = stock.AllLayers.Cast<SpriteComponent.Layer>().Single(l => l.Visible);
                        Assert.That(layer.State.Name, Is.EqualTo(model.ReferenceState));
                        var frames = model.SpriteStates[layer.State.Name].Frames;
                        if (!worktops)
                            Assert.That(layer.ActualState!.DelayCount, Is.EqualTo(frames.Count));
                        var parts = snapshot.Where(b => b.Source == uid).ToArray();
                        Assert.That(frames.Any(frame => frame.Parts.Count == parts.Length), Is.True, name);
                        Assert.That(parts.Any(b => b.SurfaceIndex != 0), Is.True, name);
                        Assert.That(parts.Min(b => b.Center.Z - b.HalfSize.Z), Is.EqualTo(bottom).Within(.00001f), name);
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
            if (root.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(root);
        }
    }
}
