using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Robust.Shared.Map;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DViewportTargetTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task DeletedHitFallsBackToMapWithoutSendingOldUid()
    {
        await Client.WaitAssertion(() =>
        {
            var fallback = new MapId(123);
            var item = CEntMan.Spawn(null, MapCoordinates.Nullspace);
            EntityUid? target = item;
            try
            {
                Assert.That(CMU3DSceneControl.ResolveTargetMap(CEntMan, fallback, ref target),
                    Is.EqualTo(MapId.Nullspace));
                Assert.That(target, Is.EqualTo(item));
            }
            finally
            {
                CEntMan.DeleteEntity(item);
            }

            Assert.That(CMU3DSceneControl.ResolveTargetMap(CEntMan, fallback, ref target), Is.EqualTo(fallback));
            Assert.That(target, Is.Null);
            Assert.That(CMU3DSceneControl.ResolveTargetMap(CEntMan, fallback, ref target), Is.EqualTo(fallback));
            Assert.That(target, Is.Null);
        });
    }
}
