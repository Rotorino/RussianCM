using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DEngineeringStockTest : GameTest
{
    [Test]
    public async Task ToolkitUsesMappedOpenLayer()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            const string prototype = "RMCEngineerKit";
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var appearance = Client.System<AppearanceSystem>();
                var sprites = Client.System<SpriteSystem>();

                foreach (var open in new[] { false, true, false })
                {
                    appearance.SetData(uid, SharedBagOpenVisuals.BagState, open ? SharedBagState.Open : SharedBagState.Closed);
                    appearance.OnChangeData(uid, sprite);
                    var state = open ? "toolkit_empty" : "toolkit";
                    Assert.That(scene.TrySpriteParts(sprite, match.Model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(match.Model.SpriteStates[state].Frames[0].Parts));
                }

                sprites.LayerSetVisible((uid, sprite), 0, false);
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
