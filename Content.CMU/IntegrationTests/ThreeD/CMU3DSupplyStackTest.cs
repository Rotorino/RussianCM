using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DSupplyStackTest : GameTest
{
    [TestCase("MaterialBones", "bones_3")]
    [TestCase("MaterialDurathread", "durathread_3")]
    [TestCase("MaterialDiamond", "diamond_3")]
    public async Task MaterialsFollowInitializedStackLayer(string prototype, string authored)
    {
        var map = await Pair.CreateTestMap();
        EntityUid uid = default;
        NetEntity net = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                uid = SEntMan.SpawnAttachedTo(prototype, map.GridCoords);
                net = SEntMan.GetNetEntity(uid);
                Server.System<PvsOverrideSystem>().AddSessionOverride(uid, ServerSession!);
            });
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapSupply" + prototype);
                var sprite = CEntMan.GetComponent<SpriteComponent>(CEntMan.GetEntity(net));
                var state = sprite.AllLayers.Single(layer => layer.Visible).RsiState.Name!;
                TestContext.Out.WriteLine($"{prototype} initialized as {state}");
                Assert.That(state, Is.EqualTo(authored));
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                Assert.That(parts, Is.SameAs(model.SpriteStates[state].Frames.Single().Parts));
            });
        }
        finally
        {
            if (uid.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(uid));
        }
    }
}
