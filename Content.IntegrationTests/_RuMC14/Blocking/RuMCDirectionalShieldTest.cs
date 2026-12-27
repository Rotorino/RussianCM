using System.Numerics;
using Content.Shared._RMC14.Explosion;
using Content.Shared.Blocking.Components;
using Content.Shared.Damage;
using Content.Shared.Damage.Systems;
using Content.Shared.Hands.EntitySystems;
using Robust.Shared.GameObjects;
using Robust.Shared.Map;
using Robust.Shared.Maths;
using Robust.Shared.Physics.Systems;

namespace Content.IntegrationTests._RuMC14.Blocking;

[TestFixture]
public sealed class RuMCDirectionalShieldTest
{
    [TestPrototypes]
    private const string Prototypes = @"
- type: entity
  id: RuMCTestWideShield
  parent: RiotShield
  components:
  - type: Blocking
    ruMCBlockArc: 200
";

    [TestCase("RiotShield", 60)]
    [TestCase("RuMCTestWideShield", 100)]
    public async Task ShieldCoversOnlyItsArc(string shieldId, int halfArc)
    {
        await using var pair = await PoolManager.GetServerClient(new PoolSettings { Dirty = true });
        var map = await pair.CreateTestMap();

        await pair.Server.WaitAssertion(() =>
        {
            var entities = pair.Server.EntMan;
            var transform = entities.System<SharedTransformSystem>();
            var damageable = entities.System<DamageableSystem>();
            var physics = entities.System<SharedPhysicsSystem>();

            var user = entities.SpawnEntity("CMMobHuman", map.GridCoords);
            var shield = entities.SpawnEntity(shieldId, map.GridCoords);
            Assert.That(entities.System<SharedHandsSystem>().TryPickupAnyHand(user, shield, checkActionBlocker: false), Is.True);
            Assert.That(entities.HasComponent<BlockingUserComponent>(user), Is.True);

            transform.SetWorldRotation(user, Angle.Zero);
            var forward = Angle.Zero.ToWorldVec();
            var position = transform.GetMapCoordinates(user);

            MapCoordinates At(Vector2 offset) => new(position.Position + offset, position.MapId);
            var front = entities.SpawnEntity("CMMultitool", At(forward * 2));
            var back = entities.SpawnEntity("CMMultitool", At(-forward * 2));

            float Hit(EntityUid? origin, EntityUid? tool = null, DamageImpact impact = default, string type = "Piercing")
            {
                var damage = new DamageSpecifier();
                damage.DamageDict[type] = 10;
                var dealt = damageable.TryChangeDamage(user, damage, origin: origin, tool: tool, impact: impact);
                Assert.That(dealt, Is.Not.Null);
                return dealt!.GetTotal().Float();
            }

            var blocked = Hit(front);
            var open = Hit(back);
            Assert.That(blocked, Is.LessThan(open), "A shield must only block attacks from the front.");

            // Both edges of the arc
            float Side(double degrees)
            {
                var offset = Angle.FromDegrees(degrees).RotateVec(forward) * 2;
                return Hit(entities.SpawnEntity("CMMultitool", At(offset)));
            }

            Assert.That(Side(halfArc - 5), Is.EqualTo(blocked));
            Assert.That(Side(5 - halfArc), Is.EqualTo(blocked));
            Assert.That(Side(halfArc + 5), Is.EqualTo(open));
            Assert.That(Side(-halfArc - 5), Is.EqualTo(open));

            // Burning has no source and is never absorbed
            var heat = Hit(back, type: "Heat");
            Assert.That(Hit(null, type: "Heat"), Is.EqualTo(heat), "A shield must not absorb burning.");

            // Explosions use the epicenter, not the thrower
            float Blast(Vector2 epicenter, EntityUid thrower)
            {
                var preparing = new ExplosionDamagePreparingEvent(At(epicenter), new DamageSpecifier());
                entities.EventBus.RaiseLocalEvent(user, ref preparing);
                return Hit(thrower, impact: DamageImpact.Explosion);
            }

            Assert.That(Blast(forward * 2, back), Is.EqualTo(blocked), "Blast in front must be blocked.");
            Assert.That(Blast(-forward * 2, front), Is.EqualTo(open), "Blast behind must go through.");

            // Projectiles use their flight, not the shooter position
            var bullet = entities.SpawnEntity("BulletPistol", At(forward * 3));
            float Shot(Vector2 velocity, EntityUid shooter)
            {
                Assert.That(physics.SetLinearVelocity(bullet, velocity), Is.True);
                return Hit(shooter, bullet);
            }

            Assert.That(Shot(-forward * 20, back), Is.EqualTo(blocked), "A bullet from the front must be blocked.");
            Assert.That(Shot(forward * 20, front), Is.EqualTo(open), "A bullet from behind must go through.");
        });

        await pair.CleanReturnAsync();
    }
}
