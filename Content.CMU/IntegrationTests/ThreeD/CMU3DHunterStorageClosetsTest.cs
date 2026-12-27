using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage.Components;
using Content.Shared.Storage.EntitySystems;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterStorageClosetsTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase("huntership",16)]
    [TestCase("huntership_lower",11)]
    [TestCase("huntership_upper",4)]
    public async Task SavedClosetsPreserveTheirContentsAndDoors(string save,int expected)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid root = default;
        EntityUid observer = default;
        CMU3DModelLibrary.Lease? library = null;
        var remaining = new List<(EntityUid Uid,NetEntity Net,EntityCoordinates Location,string Model)>();
        var models = new Dictionary<string,string>();
        try
        {
            await Client.WaitAssertion(() =>
            {
                library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                    .Where(m => m.ID.StartsWith("CMU3DHunterStorageCloset",StringComparison.Ordinal))
                    .SelectMany(m => m.SourcePrototypes.Select(id => (id,m.ID))).ToDictionary(t => t.id,t => t.ID);
                Assert.That(models,Has.Count.EqualTo(23));
            });
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(new ResPath($"/Maps/CMU14/Ships/HunterShip/{save}.yml"),
                    out var map,out _,DeserializationOptions.Default with { InitializeMaps = true }));
                root = map!.Value.Owner;
                var entities = SEntMan.AllEntityQueryEnumerator<EntityStorageComponent,TransformComponent,MetaDataComponent>();
                while (entities.MoveNext(out var uid,out var storage,out var transform,out var meta))
                {
                    if (transform.MapUid != root || meta.EntityPrototype is not {} proto || !models.TryGetValue(proto.ID,out var model))
                        continue;
                    var contents = storage.Contents.ContainedEntities.Select(e => SEntMan.GetComponent<MetaDataComponent>(e).EntityPrototype?.ID).ToList();
                    if (proto.ID.StartsWith("CMUHunterShipPlacedCMLockerFridgeClosedSouth", StringComparison.Ordinal))
                    {
                        Assert.That(contents, Is.Empty, proto.ID);
                        // The four double closets sit on the raised tiles on the lower deck.
                        if (proto.ID == "CMUHunterShipPlacedCMLockerFridgeClosedSouth")
                            model += "RaisedDeck";
                    }
                    else
                    {
                        var fill = (StorageFillComponent)proto.Components["StorageFill"].Component;
                        foreach (var item in fill.Contents)
                        {
                            Assert.That(item.SpawnProbability,Is.EqualTo(1));
                            Assert.That(contents.Count(id => id==item.PrototypeId?.Id),Is.EqualTo(item.Amount),proto.ID);
                        }
                    }
                    Assert.That(storage.Open,Is.False);
                    remaining.Add((uid,SEntMan.GetNetEntity(uid),transform.Coordinates,model));
                }
                Assert.That(remaining.Count,Is.EqualTo(expected));
                observer = SSpawnAtPosition("MobHuman",remaining[0].Location);
                Server.PlayerMan.SetAttachedEntity(session,observer);
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            while (remaining.Count>0)
            {
                var center = remaining[0].Location;
                var group = remaining.Where(e => e.Location.EntityId==center.EntityId &&
                    Vector2.Distance(e.Location.Position,center.Position)<=5).ToList();
                remaining.RemoveAll(group.Contains);
                await Server.WaitPost(() => Server.System<SharedTransformSystem>().SetCoordinates(observer,
                    new EntityCoordinates(center.EntityId,center.Position-Vector2.UnitY)));
                foreach (var opened in new bool?[] { null,true,false })
                {
                    if (opened is {} value)
                        await Server.WaitAssertion(() =>
                        {
                            var system = Server.System<SharedEntityStorageSystem>();
                            foreach (var item in group)
                            {
                                if (value)
                                    system.OpenStorage(item.Uid);
                                else
                                    system.CloseStorage(item.Uid);
                                Assert.That(SEntMan.GetComponent<EntityStorageComponent>(item.Uid).Open,Is.EqualTo(value));
                            }
                        });
                    await RunTicksSync(12);
                    await Pair.RunUntilSynced();
                    await Client.WaitAssertion(() =>
                    {
                        CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                        var view = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                        var snapshot = CMU3DLiveSceneTest.Snapshot(view);
                        foreach (var item in group)
                        {
                            var model = CProtoMan.Index<CMU3DModelPrototype>(item.Model);
                            var parts = model.SpriteStates[opened==true ? "open" : "closed"].Frames[0].Parts;
                            var boxes = snapshot.Where(b => b.Source==CEntMan.GetEntity(item.Net)).ToArray();
                            Assert.That(boxes.Length,Is.EqualTo(parts.Count),item.Model);
                            var floor = item.Model.EndsWith("RaisedDeck", StringComparison.Ordinal) ? .054f : 0f;
                            Assert.That(boxes.Min(b => b.Center.Z-b.HalfSize.Z),Is.EqualTo(floor).Within(.00001f),item.Model);
                        }
                    });
                }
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
