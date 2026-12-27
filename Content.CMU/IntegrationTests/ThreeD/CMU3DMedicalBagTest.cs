using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Foldable;
using Content.Shared.Storage.EntitySystems;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DMedicalBagTest : GameTest
{
    [Test]
    public async Task FoldedBagFollowsStockCoverAndOpenDoor()
    {
        const string prototype = "CMBodyBagFolded";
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
            await Check(true, "CMU3DMapBodyBagFolded");
            await Server.WaitPost(() => Server.System<FoldableSystem>()
                .SetFolded(uid, SEntMan.GetComponent<FoldableComponent>(uid), false));
            await Check(false, "CMU3DMapBodyBag");
            await Server.WaitPost(() => Server.System<SharedEntityStorageSystem>().OpenStorage(uid));
            await Check(false, "CMU3DMapBodyBagOpen");
        }
        finally
        {
            if (uid.IsValid())
                await Server.WaitPost(() => SEntMan.DeleteEntity(uid));
        }

        async Task Check(bool folded, string expectedModel)
        {
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
                var entity = CEntMan.GetEntity(net);
                var state = CEntMan.GetComponent<FoldableComponent>(entity);
                Assert.That(state.IsFolded, Is.EqualTo(folded));
                var match = catalog.WithFoldState(catalog.Resolve(prototype), state.IsFolded)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(entity);
                Assert.That(CMU3DLiveSceneSystem.MedicalStoragePose(catalog, sprite, match)?.Model.ID,
                    Is.EqualTo(expectedModel));
            });
        }
    }
}
