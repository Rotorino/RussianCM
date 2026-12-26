using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.UniversalRecorder;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DRecorderTest : GameTest
{
    [Test]
    public async Task RecorderAndRibbonFollowSourceVisualizers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease=Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var scene=Client.System<CMU3DLiveSceneSystem>();
            var appearance=Client.System<AppearanceSystem>();
            var sprites=Client.System<SpriteSystem>();
            var recorder=CEntMan.Spawn("RMCUniversalRecorderEmpty",MapCoordinates.Nullspace);
            var tape=CEntMan.Spawn("RMCUniversalRecorderTape",MapCoordinates.Nullspace);
            try
            {
                var model=CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapUniversalRecorder");
                var sprite=CEntMan.GetComponent<SpriteComponent>(recorder);
                foreach (var state in Enum.GetValues<UniversalRecorderVisualState>())
                {
                    appearance.SetData(recorder,UniversalRecorderVisuals.State,state);
                    appearance.OnChangeData(recorder,sprite);
                    var name="taperecorder_"+state.ToString().ToLowerInvariant();
                    var pose=model.SpriteStates[name];
                    var elapsed=.001f;
                    for (var f=0;f<pose.Frames.Count;f++)
                    {
                        sprites.LayerSetAnimationTime((recorder,sprite),UniversalRecorderVisualLayers.Base,elapsed);
                        Assert.That(scene.TryRecorderParts(recorder,sprite,model,out _,out var key),Is.True);
                        Assert.That(key,Is.EqualTo(name+":"+f));
                        elapsed+=pose.Delays[f];
                    }
                }
                model=CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapRegulationTape");
                sprite=CEntMan.GetComponent<SpriteComponent>(tape);
                Assert.That(sprites.LayerMapTryGet((tape,sprite),UniversalRecorderTapeVisualLayers.Base,out var basis,false),Is.True);
                Assert.That(sprites.LayerMapTryGet((tape,sprite),UniversalRecorderTapeVisualLayers.Ribbon,out var overlay,false),Is.True);
                void AssertTape(string state,bool loose)
                {
                    Assert.That(sprites.TryGetLayer((tape,sprite),basis,out var face,false),Is.True);
                    Assert.That(face!.State.Name,Is.EqualTo(state));
                    Assert.That(sprites.TryGetLayer((tape,sprite),overlay,out var ribbon,false),Is.True);
                    Assert.That(ribbon!.Visible,Is.EqualTo(loose));
                    Assert.That(scene.TryRecorderParts(tape,sprite,model,out var parts,out var key),Is.True);
                    Assert.That(key,Is.EqualTo(state+":0"+(loose ? ":ribbon" : "")));
                    Assert.That(parts.Count,Is.EqualTo(model.SpriteStates[state].Frames[0].Parts.Count+
                        (loose ? model.SpriteStates["ribbon_overlay"].Frames[0].Parts.Count : 0)));
                }
                foreach (var side in Enum.GetValues<UniversalRecorderTapeSide>())
                foreach (var loose in new[] {false,true})
                {
                    appearance.SetData(tape,UniversalRecorderTapeVisuals.Side,side);
                    appearance.SetData(tape,UniversalRecorderTapeVisuals.Unspooled,loose);
                    appearance.OnChangeData(tape,sprite);
                    // The stock visualizer looks up "Front"/"Back". Neither matches the prototype's qualified keys.
                    AssertTape("cassette_regulation",loose);
                }
                sprites.LayerSetRsiState((tape,sprite),basis,"cassette_flip");
                foreach (var loose in new[] {false,true})
                {
                    appearance.SetData(tape,UniversalRecorderTapeVisuals.Unspooled,loose);
                    appearance.OnChangeData(tape,sprite);
                    AssertTape("cassette_flip",loose);
                }
                sprites.LayerSetColor((tape,sprite),UniversalRecorderTapeVisualLayers.Ribbon,Color.Red);
                Assert.That(scene.TryRecorderParts(tape,sprite,model,out _,out _),Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(tape);
                CEntMan.DeleteEntity(recorder);
            }
        });
    }
}
