using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DBeaconsTest : GameTest
{
    [Test]
    public async Task StationBeaconUsesLiveBaseLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>()
                .Where(m => m.ID == "CMU3DMapStationBeacon").ToArray();
            Assert.That(models, Has.Length.EqualTo(1));
            foreach (var model in models)
            foreach (var owner in model.SourcePrototypes)
            {
                var uid = CEntMan.Spawn(owner, MapCoordinates.Nullspace);
                try
                {
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                    Assert.That(catalog.Resolve(owner)!.Value.Model, Is.SameAs(model));
                    var sprites = Client.System<SpriteSystem>();
                    sprites.SetVisible((uid, sprite), true);
                    sprites.LayerSetVisible((uid, sprite), "base", true);
                    foreach (var state in new[] { "icon", "blink", "icon" })
                    {
                        sprites.LayerSetRsiState((uid, sprite), "base", state);
                        Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True, owner);
                        Assert.That(model.SpriteStates[state].Frames.Any(f => ReferenceEquals(f.Parts, parts)),
                            Is.True, owner);
                    }
                    sprites.LayerSetVisible((uid, sprite), "base", false);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(uid);
                }
            }
        });
    }
}
