using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DSubstationsTest : GameTest
{
    [TestCase("SubstationBasic", "CMU3DMapSubstationFloor")]
    [TestCase("SubstationBasicEmpty", "CMU3DMapSubstationFloor")]
    [TestCase("SubstationWallBasic", "CMU3DMapSubstationSouth")]
    public async Task SubstationUsesStockScreen(string prototype, string id)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var model = CProtoMan.Index<CMU3DModelPrototype>(id);
                Assert.That(scene.TrySubstationParts(uid, sprite, model, out var parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(model.SpriteStates[model.ReferenceState!].Frames[0].Parts));
                Client.System<SpriteSystem>().LayerSetVisible((uid, sprite), 1, false);
                Assert.That(scene.TrySubstationParts(uid, sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
