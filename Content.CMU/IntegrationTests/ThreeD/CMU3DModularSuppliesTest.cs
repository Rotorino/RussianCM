using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DModularSuppliesTest : GameTest
{
    [Test]
    public async Task SupplyLidsAndContentsFollowVisibleLayers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var sprites = Client.System<SpriteSystem>();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            void Check(string id, Action<EntityUid, SpriteComponent, Func<string, string>> run)
            {
                var match = catalog.Resolve(id)!.Value;
                Assert.That(match.Exact, Is.True);
                var model = match.Model;
                Assert.That(model.ID, Is.EqualTo("CMU3DMapModular" + id));
                var uid = CEntMan.Spawn(id, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    string Expect(string state)
                    {
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True,
                            id + " " + state);
                        Assert.That(parts, Is.EqualTo(model.SpriteStates[state].Frames[0].Parts));
                        return key;
                    }

                    run(uid, sprite, Expect);
                    sprites.LayerSetVisible((uid, sprite), 0, false);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }

            Check("RMCBoxMagazineSMGNailgun", (uid, sprite, expect) =>
            {
                sprites.LayerSetRsiState((uid, sprite), 4, "supply_lid_small_closed");
                sprites.LayerSetRsiState((uid, sprite), 5, "supply_lid_small_closed_marking");
                sprites.LayerSetVisible((uid, sprite), 1, false);
                var closed = expect("supply_lid_small_closed");
                sprites.LayerSetVisible((uid, sprite), 1, true);
                sprites.LayerSetRsiState((uid, sprite), 1, "supply_ammo_small_full");
                Assert.That(expect("supply_lid_small_closed"), Is.EqualTo(closed));
                sprites.LayerSetRsiState((uid, sprite), 4, "supply_lid_small_open");
                sprites.LayerSetRsiState((uid, sprite), 5, "supply_lid_small_open_marking");
                foreach (var level in new[] { "full", "high", "medium", "low" })
                {
                    var state = "supply_ammo_small_" + level;
                    sprites.LayerSetRsiState((uid, sprite), 1, state);
                    Assert.That(expect(state), Is.Not.EqualTo(closed));
                }

                sprites.LayerSetVisible((uid, sprite), 1, false);
                expect("supply_box_small");
            });
            Check("RMCBoxBulletsRifle", (uid, sprite, expect) =>
            {
                foreach (var level in new[] { "full", "high", "medium", "low" })
                {
                    var state = "rifle_ammo_" + level + "_rounds_";
                    sprites.LayerSetVisible((uid, sprite), 3, true);
                    sprites.LayerSetVisible((uid, sprite), 4, true);
                    sprites.LayerSetRsiState((uid, sprite), 3, state + "base");
                    sprites.LayerSetRsiState((uid, sprite), 4, state + "color");
                    expect(state + "base");
                }

                sprites.LayerSetVisible((uid, sprite), 3, false);
                sprites.LayerSetVisible((uid, sprite), 4, false);
                expect("rifle_box");
            });
            Check("RMCBoxShotgunBuckshot8g", (uid, sprite, expect) =>
            {
                sprites.LayerSetVisible((uid, sprite), 4, false);
                var filled = expect("smallshell_box");
                sprites.LayerSetVisible((uid, sprite), 4, true);
                Assert.That(expect("smallshell_empty"), Is.Not.EqualTo(filled));
            });
        });
    }
}
