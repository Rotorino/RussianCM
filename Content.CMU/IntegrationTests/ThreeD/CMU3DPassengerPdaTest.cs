using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Shared.Containers;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DPassengerPdaTest : GameTest
{
    [Test]
    public async Task CardLampFollowsIdSlot()
    {
        var map = await Pair.CreateTestMap();
        EntityUid uid = default;
        NetEntity net = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                uid = SEntMan.SpawnAttachedTo("PassengerPDA", map.GridCoords);
                net = SEntMan.GetNetEntity(uid);
                Server.System<PvsOverrideSystem>().AddSessionOverride(uid, ServerSession!);
            });
            foreach (var occupied in new[] { true, false })
            {
                if (!occupied)
                {
                    await Server.WaitAssertion(() =>
                    {
                        var containers = Server.System<SharedContainerSystem>();
                        Assert.That(containers.TryGetContainer(uid, Content.Shared.PDA.PdaComponent.PdaIdSlotId, out var slot));
                        SEntMan.DeleteEntity(slot!.ContainedEntities.Single());
                    });
                }
                await Pair.RunTicksSync(15);
                await Pair.RunUntilSynced();
                await Client.WaitAssertion(() =>
                {
                    using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                    var model = CProtoMan.Index<CMU3DModelPrototype>("CMU3DMapSmallGoodsPassengerPDA");
                    var sprite = CEntMan.GetComponent<SpriteComponent>(CEntMan.GetEntity(net));
                    var scene = Client.System<CMU3DLiveSceneSystem>();
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True);
                    Assert.That(key, Is.EqualTo(occupied ? "pda:0" : "pda:0:card-removed"));
                    Assert.That(parts.Any(p => p.Label == "ID lamp" && p.Unshaded), Is.EqualTo(occupied));
                    Assert.That(parts.Count, Is.EqualTo(occupied ? 81 : 80));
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
