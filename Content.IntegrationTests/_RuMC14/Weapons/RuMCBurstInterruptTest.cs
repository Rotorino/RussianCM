#pragma warning disable RA0002
#nullable enable
using System.Numerics;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Weapons.Ranged.Components;
using Content.Shared.Weapons.Ranged.Systems;
using Robust.Shared.GameObjects;
using Robust.Shared.Map;

namespace Content.IntegrationTests._RuMC14.Weapons;

[TestFixture]
public sealed class RuMCBurstInterruptTest : GameTest
{
    [TestPrototypes]
    private const string Prototypes = """
        - type: entity
          parent: BaseItem
          id: RuMCBurstInterruptGun
          components:
          - type: Gun
            selectedMode: Burst
            availableModes: [Burst]
            burstFireRate: 2
            shotsPerBurst: 3
            resetOnHandSelected: false
          - type: BasicEntityAmmoProvider
            proto: CartridgeRiflePractice
            capacity: 10

        - type: entity
          parent: RuMCBurstInterruptGun
          id: RuMCBurstInterruptGunOneShot
          components:
          - type: BasicEntityAmmoProvider
            proto: CartridgeRiflePractice
            capacity: 1
        """;

    private EntityUid? _originalAttached;
    private EntityUid _player;
    private EntityCoordinates _coords;

    [SetUp]
    public async Task SetUpPlayer()
    {
        var map = await Pair.CreateTestMap();
        _coords = map.GridCoords;
        await Server.WaitPost(() =>
        {
            _originalAttached = ServerSession!.AttachedEntity;
            _player = SSpawnAtPosition("MobHuman", _coords);
            Server.PlayerMan.SetAttachedEntity(ServerSession, _player);
        });
        await Pair.RunUntilSynced();
    }

    [TearDown]
    public async Task TearDownPlayer()
    {
        if (!Server.IsAlive)
            return;

        await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(ServerSession!, _originalAttached));
        await Pair.RunUntilSynced();
    }

    [Test]
    public async Task LeavingHandsStopsBurst()
    {
        EntityUid uid = default;
        await Server.WaitAssertion(() =>
        {
            uid = SSpawnAtPosition("RuMCBurstInterruptGun", _coords);
            Assert.That(Server.System<SharedHandsSystem>().TryPickupAnyHand(_player, uid, checkActionBlocker: false), Is.True);
            Shoot(_player, uid);
        });
        await AssertBurst(uid, true);

        await Server.WaitAssertion(() =>
        {
            Assert.That(Server.System<SharedHandsSystem>().TryDrop(_player, uid, checkActionBlocker: false), Is.True);

            var gun = SComp<GunComponent>(uid);
            Assert.That(gun.BurstActivated, Is.False);
            Assert.That(gun.BurstShotsCount, Is.Zero);
            Assert.That(gun.ShootCoordinates, Is.Null);
            Assert.That((gun.NextFire - SGameTiming.CurTime).TotalSeconds, Is.GreaterThanOrEqualTo(gun.BurstCooldown),
                "stowing must not skip the burst recovery delay");
        });

        await Pair.RunTicksSync(90);
        await AssertBurst(uid, false);
        await Server.WaitAssertion(() =>
            Assert.That(SComp<BasicEntityAmmoProviderComponent>(uid).Count, Is.EqualTo(9),
                "the rest of the burst must not fire outside the hands"));
    }

    [Test]
    public async Task EmptyGunSyncsBurstReset()
    {
        // Not held, the client can't predict the reset and relies on the server state.
        EntityUid uid = default;
        await Server.WaitAssertion(() =>
        {
            uid = SSpawnAtPosition("RuMCBurstInterruptGunOneShot", _coords);
            Shoot(uid, uid);
        });
        await AssertBurst(uid, true);

        await Pair.RunTicksSync(90);
        await AssertBurst(uid, false);
    }

    private void Shoot(EntityUid user, EntityUid uid)
    {
        var gun = SComp<GunComponent>(uid);
        gun.ShootCoordinates = _coords.Offset(new Vector2(10, 0));
        Server.System<SharedGunSystem>().AttemptShoot(user, (uid, gun));
        Assert.That(gun.BurstShotsCount, Is.EqualTo(1), "the first shot must start the burst");
    }

    /// <summary>Checks the burst flag on both the server and the client.</summary>
    private async Task AssertBurst(EntityUid uid, bool active)
    {
        await Pair.RunTicksSync(5);
        await Server.WaitAssertion(() =>
            Assert.That(SComp<GunComponent>(uid).BurstActivated, Is.EqualTo(active), "server"));

        var clientUid = ToClientUid(uid);
        await Client.WaitAssertion(() =>
            Assert.That(CComp<GunComponent>(clientUid).BurstActivated, Is.EqualTo(active), "client"));
    }
}
