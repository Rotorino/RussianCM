using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DEmptyPackTest : GameTest
{
    [Test]
    public async Task EmptyPackDefersPaintedContentsAndLabels()
    {
        const string prototype = "CMBloodPack";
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
                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                var entity = CEntMan.GetEntity(net);
                var model = catalog.Resolve(prototype)!.Value.Model;
                Assert.That(model.ID, Is.EqualTo("CMU3DMapEmptyPackCMBloodPack"));
                var sprite = CEntMan.GetComponent<SpriteComponent>(entity);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.True);
                var sprites = Client.System<SpriteSystem>();
                foreach (var index in new[] { 0, 2 })
                {
                    sprites.LayerSetColor((entity, sprite), index, Color.White);
                    sprites.LayerSetVisible((entity, sprite), index, true);
                    Assert.That(scene.TrySpriteParts(sprite, model, out _, out _), Is.False);
                    sprites.LayerSetVisible((entity, sprite), index, false);
                }
            });
        }
        finally
        {
            if (uid.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(uid));
        }
    }
}
