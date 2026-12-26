using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Storage;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPocketGoodsTest : GameTest
{
    [Test]
    public async Task BoxFollowsItemMapperOnRemoval()
    {
        var map = await Pair.CreateTestMap();
        EntityUid uid = default;
        NetEntity net = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                uid = SEntMan.SpawnAttachedTo("RMCCrayonBox", map.GridCoords);
                net = SEntMan.GetNetEntity(uid);
                Server.System<PvsOverrideSystem>().AddSessionOverride(uid, ServerSession!);
            });
            foreach (var filled in new[] { true, false })
            {
                if (!filled)
                {
                    await Server.WaitAssertion(() =>
                    {
                        var items = SEntMan.GetComponent<StorageComponent>(uid).StoredItems;
                        Assert.That(items.Count, Is.EqualTo(6));
                        var purple = items.Keys.Single(id =>
                            SEntMan.GetComponent<MetaDataComponent>(id).EntityPrototype?.ID == "RMCCrayonPurple");
                        SEntMan.DeleteEntity(purple);
                    });
                }
                await Pair.RunTicksSync(15);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                    var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapSmallGoodsCrayonBox");
                    var sprite = CEntMan.GetComponent<SpriteComponent>(CEntMan.GetEntity(net));
                    var scene = Client.System<CMU3DLiveSceneSystem>();
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                    Assert.That(parts.Any(p => p.Label == "purple"), Is.EqualTo(filled));
                    Assert.That(parts.Any(p => p.Label == "red"), Is.True);
                    Assert.That(parts.Count, Is.EqualTo(filled ? 73 : 69));
                });
            }
        }
        finally
        {
            if (uid.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(uid));
        }
    }
}
