using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Power;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DGeothermalGeneratorTest : GameTest
{
    [TestCase("RMCGeneratorFusionColonyNoMapIcon")]
    [TestCase("CMUGeneratorThermoNoMapIcon")]
    public async Task GeneratorFollowsRepairAndOutputDisplay(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var appearance = Client.System<AppearanceSystem>();
                var sprites = Client.System<SpriteSystem>();
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapGeothermalGenerator");
                foreach (var (value,state) in new[]
                         {
                             (RMCFusionReactorVisuals.Off,"off"), (RMCFusionReactorVisuals.Weld,"weld"),
                             (RMCFusionReactorVisuals.Wire,"wire"), (RMCFusionReactorVisuals.Wrench,"wrench"),
                             (RMCFusionReactorVisuals.Ten,"on-10"), (RMCFusionReactorVisuals.TwentyFive,"on-25"),
                             (RMCFusionReactorVisuals.Fifty,"on-50"), (RMCFusionReactorVisuals.SeventyFive,"on-75"),
                             (RMCFusionReactorVisuals.Hundred,"on-100"),
                         })
                {
                    appearance.SetData(uid, RMCFusionReactorLayers.Layer, value);
                    appearance.OnChangeData(uid, sprite);
                    var pose = model.SpriteStates[state];
                    var elapsed = .001f;
                    for (var i=0; i<pose.Frames.Count; i++)
                    {
                        sprites.LayerSetAnimationTime((uid,sprite),"base",elapsed);
                        Assert.That(scene.TrySpriteParts(sprite,model,out _,out var key),Is.True);
                        Assert.That(key,Is.EqualTo(state+":"+i));
                        elapsed += pose.Delays[i];
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
