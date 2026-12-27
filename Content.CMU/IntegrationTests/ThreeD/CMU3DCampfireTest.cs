using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Campfire;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCampfireTest : GameTest
{
    [TestCase("RMCBrazier", "brazier", 4)]
    [TestCase("RMCCampfire", "campfire", 5)]
    public async Task BurningLayerSelectsEveryFlameFrame(string prototype, string basis, int frameCount)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var source = catalog.Resolve(prototype)!.Value;
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var appearance = Client.System<AppearanceSystem>();
            var sprites = Client.System<SpriteSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var lit in new[] { false, true, false })
                {
                    appearance.SetData(uid, CampfireVisuals.Lit, lit);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(CMU3DOutdoorAppearance.Resolve(prototype, sprite), Is.EqualTo(CMU3DOutdoorSprite.None));
                    for (var i = 0; i < (lit ? frameCount : 1); i++)
                    {
                        sprites.LayerSetAnimationTime((uid, sprite), "burning", i * .3f + .001f);
                        Assert.That(scene.TryCampfire(catalog, uid, sprite, source, out var selected, out var parts, out var key), Is.True);
                        Assert.That(key, Is.EqualTo(lit ? $"burning:{i}" : $"{basis}:0"));
                        Assert.That(selected.Model.ID, Is.EqualTo(prototype == "RMCCampfire"
                            ? "CMU3DMapBurningCampfire" : source.Model.ID));
                        if (prototype == "RMCCampfire")
                            Assert.That(parts.Any(part => part.Label == "Stone ring finish"), Is.True);
                        Assert.That(scene.AddModel(uid, parts, default, 0, Color.White, float.PositiveInfinity), Is.True);
                    }
                }
                sprites.LayerSetColor((uid, sprite), 0, Color.Red);
                Assert.That(scene.TryCampfire(catalog, uid, sprite, source, out _, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
