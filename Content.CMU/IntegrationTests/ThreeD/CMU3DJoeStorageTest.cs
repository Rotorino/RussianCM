using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Sprite;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DJoeStorageTest : GameTest
{
    private const string Spawner = "CMUCharonsCrucibleJoeStorageSpawnerSurvivorLasalle";

    [Test]
    public async Task CharonStorageUsesTheReplicatedBag()
    {
        var map = await Pair.CreateTestMap();
        EntityUid id = default;
        NetEntity net = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                id = SEntMan.SpawnAttachedTo(Spawner, map.GridCoords);
                net = SEntMan.GetNetEntity(id);
                Server.System<PvsOverrideSystem>().AddSessionOverride(id, ServerSession!);
            });
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
                var catalog = new CMU3DSceneCatalog(models, _ => null);
                var entity = CEntMan.GetEntity(net);
                var random = CEntMan.GetComponent<RandomSpriteComponent>(entity);
                var sprite = CEntMan.GetComponent<SpriteComponent>(entity);
                var match = catalog.ResolveRandomSprite(Spawner, random.Selected)!.Value;
                Assert.That(match.Exact, Is.True);
                Assert.That(match.Model.ReferenceState, Is.EqualTo(random.Selected["bag"].State));
                Assert.That(sprite.AllLayers.Single(layer => layer.Visible).RsiState.Name, Is.EqualTo(match.Model.ReferenceState));
                foreach (var i in new[] { 1, 2 })
                {
                    var selected = new Dictionary<string, (string State, Color? Color)>
                    {
                        ["bag"] = ($"working_joe_storage_bluebag{i}_alt", null)
                    };
                    var choice = catalog.ResolveRandomSprite(Spawner, selected)!.Value;
                    Assert.That(choice.Model.ID, Is.EqualTo("CMU3DJoeStorageBluebag" + i));
                    selected["bag"] = (selected["bag"].State, Color.Red);
                    Assert.That(catalog.ResolveRandomSprite(Spawner, selected), Is.Null);
                }

                var fixedOwners = 0;
                foreach (var model in models.Where(v => v.ID.StartsWith("CMU3DJoeStorage", StringComparison.Ordinal)))
                {
                    foreach (var owner in model.SourcePrototypes)
                    {
                        var resolved = catalog.Resolve(owner)!.Value;
                        Assert.That(resolved.Exact && resolved.Model.ID == model.ID, Is.True, owner);
                        var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                        try
                        {
                            var source = CEntMan.GetComponent<SpriteComponent>(uid);
                            Assert.That(source.AllLayers.Single(layer => layer.Visible).RsiState.Name, Is.EqualTo(model.ReferenceState));
                            Assert.That(source.Offset, Is.EqualTo(new Vector2(0, .25f)));
                            Assert.That(source.NoRotation, Is.True);
                            Assert.That(CMU3DSceneLayout.RenderYaw(model, MathF.PI, true, false),
                                Is.EqualTo(MathF.PI).Within(1e-5f));
                            fixedOwners++;
                        }
                        finally
                        {
                            CEntMan.DeleteEntity(uid);
                        }
                    }
                }
                Assert.That(fixedOwners, Is.EqualTo(6));
            });
        }
        finally
        {
            await Server.WaitPost(() => SEntMan.DeleteEntity(id));
        }
    }

    [Test]
    public void BackingRequiresAnOccupiedBayOnTheSameGridAndFacing()
    {
        var shared = new CMU3DJoeBays();
        var parent = new EntityUid(10);
        var occupied = new EntityUid(1);
        var backing = new EntityUid(2);
        shared.Add(occupied, parent, Vector2.Zero, MathF.PI, "CMU3DJoeStorageBluebag1");
        shared.Add(new EntityUid(3), new EntityUid(11), Vector2.Zero, MathF.PI, "CMU3DJoeStorageEmpty");
        shared.Add(new EntityUid(4), parent, Vector2.One, MathF.PI, "CMU3DJoeStorageEmpty");
        shared.Add(new EntityUid(5), parent, Vector2.Zero, 0, "CMU3DJoeStorageEmpty");
        Assert.That(shared.Backings(), Is.Empty);
        shared.Add(backing, parent, Vector2.Zero, MathF.PI, "CMU3DJoeStorageEmpty");
        Assert.That(shared.Backings(), Is.EquivalentTo(new[] { backing }));
        shared.Add(new EntityUid(6), parent, Vector2.Zero, MathF.PI, "CMU3DJoeStorageBluebag2");
        Assert.That(shared.Backings(), Is.Empty);
    }
}
