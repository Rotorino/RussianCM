using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DDeckCableTest : GameTest
{
    [TestCase("RMCOrbitalCannonCable", "CMU3DMapDeckCables", "cannon_cables", "Cable shadow")]
    [TestCase("RMCOrbitalCannonCableConnector", "CMU3DMapDeckConnector", "cannon_cable_connector", "Socket contact face")]
    public async Task DeckFixtureFollowsItsSource(string prototype, string expectedModel, string state, string part)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var match = catalog.Resolve(prototype)!.Value;
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.That(match.Exact, Is.True);
                Assert.That(match.Model.ID, Is.EqualTo(expectedModel));
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out var key), Is.True);
                Assert.That(key, Is.EqualTo(state+":0"));
                Assert.That(parts.Any(p => p.Label == part), Is.True);
                Assert.That(scene.AddModel(uid, parts, default, 0, Color.White, float.PositiveInfinity), Is.True);
                Client.System<SpriteSystem>().LayerSetColor((uid, sprite), 0, Color.Black);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
