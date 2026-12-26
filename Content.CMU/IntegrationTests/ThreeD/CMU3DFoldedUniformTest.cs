using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DFoldedUniformTest : GameTest
{
    [TestCase("JumpsuitMarine")]
    [TestCase("RMCJumpsuitTMCC")]
    [TestCase("CMJumpsuitMarineFormal")]
    [TestCase("CMJumpsuitSPP")]
    [TestCase("RMCJumpsuitMarsoc")]
    public async Task FoldedUniformRequiresOriginalUnadornedIcon(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var sprites = Client.System<SpriteSystem>();
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out var key), Is.True);
                Assert.That(key, Is.EqualTo("icon:0"));
                if (prototype == "JumpsuitMarine")
                {
                    foreach (var pattern in new[] { "jungle", "desert", "snow", "classic", "urban" })
                    {
                        var rsi = $"_RMC14/Objects/Clothing/Uniforms/Marine/standard/{pattern}.rsi";
                        Assert.That(catalog.FoldedUniform(match, rsi)?.Model.ReferenceRsi, Is.EqualTo(rsi));
                    }
                    Assert.That(catalog.FoldedUniform(match, "unknown.rsi"), Is.Null);
                }

                sprites.LayerSetRsiState((uid, sprite), 1, "icon");
                sprites.LayerSetVisible((uid, sprite), 1, true);
                Assert.That(scene.TrySpriteParts(sprite, match.Model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

}
