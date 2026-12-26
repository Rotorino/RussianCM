using System.Numerics;
using System.Linq;
using Content.Client.Clickable;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.Prototypes;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.Yautja;
using Robust.Client.GameObjects;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterLoadoutBankTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase("huntership")]
    [TestCase("huntership_lower")]
    public Task SavedCompleteLoadoutRowsExposeOneClickableOwner(string mapName) => CheckRows(mapName,false);

    [Explicit("Stock replacement owners log a missing ActivatableUI key during component startup.")]
    [TestCase("huntership")]
    [TestCase("huntership_lower")]
    public Task RemovedLoadoutPrimaryPromotesNextSection(string mapName) => CheckRows(mapName,true);

    private async Task CheckRows(string mapName, bool removePrimary)
    {
        var rows = mapName == "huntership"
            ? new[] { (33.5f,72.5f,5), (52.5f,72.5f,2), (55.5f,72.5f,2) }
            : new[] { (67.5f,67.5f,4), (57.5f,70.5f,5) };
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid mapRoot = default;
        CMU3DModelLibrary.Lease? library = null;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var loader = Server.System<MapLoaderSystem>();
                Assert.That(loader.TryLoadMap(new ResPath($"/Maps/CMU14/Ships/HunterShip/{mapName}.yml"),
                    out var map, out _, DeserializationOptions.Default with { InitializeMaps = true }));
                mapRoot = map!.Value.Owner;
            });
            foreach (var (x,y,length) in rows)
            {
                var sections = new SortedDictionary<float, EntityUid>();
                var network = new List<NetEntity>();
                await Server.WaitAssertion(() =>
                {
                    var query = SEntMan.AllEntityQueryEnumerator<YautjaGearRackComponent, TransformComponent>();
                    EntityUid grid = default;
                    while (query.MoveNext(out var uid, out _, out var transform))
                    {
                        var pos = transform.LocalPosition;
                        if (transform.MapUid != mapRoot || pos.Y != y || pos.X < x || pos.X >= x+length)
                            continue;
                        sections.Add(pos.X, uid);
                        grid = transform.ParentUid;
                    }
                    Assert.That(sections, Has.Count.EqualTo(length));
                    foreach (var uid in sections.Values)
                        network.Add(SEntMan.GetNetEntity(uid));
                    var observer = SSpawnAtPosition("MobHuman", new EntityCoordinates(grid, new Vector2(x+(length-1)/2f,y-1)));
                    Server.PlayerMan.SetAttachedEntity(session, observer);
                });
                for (var start = 0; start <= (removePrimary ? 1 : 0); start++)
                {
                    if (start == 1)
                        await Server.WaitPost(() => SEntMan.DeleteEntity(sections[x]));
                    await RunTicksSync(12);
                    await Pair.RunUntilSynced();
                    if (!removePrimary && library == null)
                    {
                        await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
                        await RunTicksSync(1);
                        await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
                        await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
                    }
                    await Client.WaitAssertion(() =>
                    {
                        CMU3DSceneBox[] boxes = [];
                        var origin = Vector2.Zero;
                        if (!removePrimary)
                        {
                            CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                            var view = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                            origin = view.SceneOrigin;
                            boxes = CMU3DLiveSceneTest.Snapshot(view).ToArray();
                        }
                        for (var i = start; i < length; i++)
                        {
                            var uid = CEntMan.GetEntity(network[i]);
                            var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                            Assert.That(sprite.Visible, Is.EqualTo(i == start));
                            Assert.That(CEntMan.HasComponent<ClickableComponent>(uid), Is.EqualTo(i == start));
                            if (i != start)
                            {
                                Assert.That(boxes.Any(b => b.Source == uid), Is.False);
                                continue;
                            }
                            var width = length - start;
                            Assert.That(sprite.Offset, Is.EqualTo(new Vector2((width-1)/2f,.5f)));
                            var sprites = Client.System<SpriteSystem>();
                            Assert.That(sprites.TryGetLayer((uid,sprite),0,out var body,false));
                            Assert.That(sprites.TryGetLayer((uid,sprite),1,out var glow,false));
                            Assert.That(body!.Visible);
                            Assert.That(glow!.Visible, Is.False);
                            var file = width == 1 ? "pred_vendor" : $"pred_vendor_merged_{width}";
                            Assert.That(((ISpriteLayer)body).ActualRsi?.Path.ToString(), Does.EndWith($"/{file}.rsi"));
                            Assert.That(body.State.Name, Is.EqualTo(width == 1 ? "pred_vendor_left" : "pred_vendor_merged"));
                            if (!removePrimary)
                            {
                                var models = Client.ResolveDependency<IPrototypeManager>();
                                var id = width == 4 ? "CMU3DHunterLoadoutBank4Grate" : $"CMU3DHunterLoadoutBank{width}";
                                var model = models.Index<CMU3DModelPrototype>(id);
                                var parts = model.SpriteStates["pred_vendor_merged"].Frames[body.AnimationFrame].Parts;
                                var solids = boxes.Where(b => b.Source == uid).ToArray();
                                Assert.That(solids.Select(b => b.SurfaceIndex),
                                    Is.EquivalentTo(parts.Select(p => models.Index(p.Surface!.Value).AtlasIndex)), id);
                                var left = solids.Min(b => b.Center.X - b.HalfSize.X);
                                Assert.That(left + origin.X, Is.EqualTo(x - .5f).Within(.0001f));
                                for (var col = 0; col < width; col++)
                                {
                                    var cx = left + col + .5f;
                                    var bottom = solids.Where(b => MathF.Abs(cx-b.Center.X) < b.HalfSize.X)
                                        .Min(b => b.Center.Z-b.HalfSize.Z);
                                    Assert.That(bottom, Is.EqualTo(width == 4 && col is 1 or 2 ? .054f : 0f).Within(.0001f));
                                }
                            }
                        }
                    });
                }
            }
        }
        finally
        {
            if (library != null)
                await Client.WaitPost(() =>
                {
                    Client.System<CMU3DLiveSceneSystem>().Close();
                    library.Dispose();
                });
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
            if (mapRoot.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(mapRoot);
        }
    }
}
