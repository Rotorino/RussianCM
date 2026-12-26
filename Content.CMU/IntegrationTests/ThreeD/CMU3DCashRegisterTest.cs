using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DCashRegisterTest : GameTest
{
    [TestCase("RMCCashRegisterOff", "CMU3DMapTillSouth")]
    public async Task TillDrawerFollowsStorageAppearance(string prototype, string modelId)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var appearance = Client.System<AppearanceSystem>();
                foreach (var state in new[] {SharedBagState.Closed, SharedBagState.Open, SharedBagState.Closed})
                {
                    appearance.SetData(uid, SharedBagOpenVisuals.BagState, state);
                    appearance.OnChangeData(uid, sprite);
                    var key = model.ReferenceState + (state == SharedBagState.Open ? "-open" : "");
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[key].Frames[0].Parts));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
