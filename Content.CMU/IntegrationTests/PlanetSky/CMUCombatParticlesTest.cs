using System;
using System.Linq;
using System.Numerics;
using Content.Client.CMU14.PlanetSky;
using Content.Shared.CMU14.Particles;
using Content.Shared._RMC14.Weapons.Ranged.Prediction;
using Robust.Shared.Physics.Systems;
using ParticleSystem = Content.Client.CMU14.Particles.ParticleSystem;
using Content.Client.Explosion;
using Content.IntegrationTests.Fixtures;
using Content.IntegrationTests.Fixtures.Attributes;
using Content.Shared.CCVar;
using Content.Shared.Explosion.Components;
using Content.Server.Explosion.EntitySystems;
using Content.Shared.Projectiles;
using Robust.Client.Graphics;
using Robust.Shared.GameObjects;
using Robust.Shared.Prototypes;
using Robust.Shared.Map;
using Robust.Shared.Physics.Components;
using Robust.Shared.Timing;
using static Content.Client.CMU14.PlanetSky.CMUCombatParticles;

namespace Content.IntegrationTests.CMU14.PlanetSky;

[TestFixture]
public sealed class CMUCombatParticlesTest : GameTest
{
    [TestCase(false)]
    [TestCase(true)]
    public async Task MortarLightExpiresWhileExplosionVisualsAreStillPresent(bool disableFlash)
    {
        await OverrideCVar(Side.Client, CCVars.DisableFlashEffect, disableFlash);
        var map = await Pair.CreateTestMap();
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        var center = new MapCoordinates(12, 0, map.MapId);
        EntityUid flash = default;
        EntityUid visual = default;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var listener = SEntMan.SpawnEntity("CMMobHuman", map.GridCoords);
                Server.PlayerMan.SetAttachedEntity(session, listener);
            });
            await Pair.RunUntilSynced();
            await Server.WaitAssertion(() =>
                Server.System<ExplosionSystem>().QueueExplosion(center, "RMCMortar", 1000f, 2f, 30.1f, null));
            await Pair.RunUntilSynced();
            await Pair.RunTicksSync(3);
            await Client.WaitAssertion(() =>
            {
                var query = CEntMan.AllEntityQueryEnumerator<ExplosionVisualsComponent, ExplosionVisualsTexturesComponent>();
                while (query.MoveNext(out var uid, out var explosion, out var textures))
                {
                    if (explosion.Epicenter != center)
                        continue;

                    visual = uid;
                    flash = textures.LightEntity;
                    break;
                }

                Assert.That(CEntMan.EntityExists(visual), Is.True, "Missing mortar visuals");
                if (!disableFlash)
                    Assert.That(CEntMan.HasComponent<Content.Client.Light.Components.LightFadeComponent>(flash),
                        Is.False, "CMU controls the powered flash, a second animation would overwrite its energy");
                Assert.That(Count(map.MapId, Shape.Pressure), Is.Zero, "Powered mortar has a screen shockwave");
                Assert.That(CEntMan.GetComponent<ExplosionVisualsTexturesComponent>(visual).CMUHideSmokeWave, Is.True);
                Assert.That(CEntMan.EntityExists(flash), Is.EqualTo(!disableFlash), "Initial light should respect flash settings");
            });

            await Pair.RunSeconds(0.55f);
            await Client.WaitAssertion(() =>
            {
                Assert.That(CEntMan.EntityExists(visual), Is.True, "Test requires the server effect to outlive the flash");
                Assert.That(CEntMan.EntityExists(flash), Is.False, "Mortar flash still lights the map");
            });
        }
        finally
        {
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
        }
    }

    private int Count(MapId map, Shape type)
    {
        var particles = Client.System<CMUCombatParticleSystem>().Particles;
        var now = Client.ResolveDependency<IGameTiming>().CurTime.TotalSeconds;
        var count = 0;
        for (var i = 0; i < Capacity; i++)
            if (particles.TrySample(i, now, map, out var sample) && sample.Type == type)
                count++;
        return count;
    }

    [TestCase("CMWallMetal", 8000, null, true, false)]
    [TestCase("CMWallMetal", 0, null, false, false)]
    [TestCase("CMBarricadeSandbag", 8000, null, false, true)]
    [TestCase("RMCFloraTree01", 8000, "CMUImpactDebrisWoodChips", false, false)]
    [TestCase("CMMobHuman", 8000, "CMUParticleBloodSplatterSpray", false, false)]
    [TestCase("CMXenoRunner", 8000, "CMUParticleBloodSplatterSpray", false, false)]
    [TestCase("RMCXenoCrusher", 8000, "CMUParticleBloodSplatterSpray", true, false)]
    [TestCase("RMCXenoRavagerHedgehog", 8000, "CMUParticleBloodSplatterSpray", true, false)]
    [TestCase("CMXenoWarriorBulwark", 8000, "CMUParticleBloodSplatterSpray", true, false)]
    public async Task OneBurstPerBullet(string target, int budget, string? emitter, bool sparks, bool chips)
    {
        await OverrideCVar(Side.Client, CMUParticleCVars.CMUParticleQuality, 3);
        await OverrideCVar(Side.Client, CMUParticleCVars.CMUParticleGlobalBudget, budget);
        var map = await Pair.CreateTestMap();
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var viewer = SEntMan.SpawnEntity("CMMobHuman", map.GridCoords.Offset(Vector2.UnitY));
                Server.PlayerMan.SetAttachedEntity(session, viewer);
            });
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() => Client.System<ParticleSystem>().KillAll());
            await Server.WaitAssertion(() =>
            {
                var victim = SEntMan.SpawnEntity(target, map.GridCoords);
                var bullet = SEntMan.SpawnEntity("RMCBulletSentry", map.GridCoords);
                Server.System<SharedPhysicsSystem>().SetLinearVelocity(bullet, new Vector2(20, 0));
                Server.System<SharedProjectileSystem>().ProjectileCollide(
                    (bullet, SEntMan.GetComponent<ProjectileComponent>(bullet), SEntMan.GetComponent<PhysicsComponent>(bullet)), victim);
            });
            await Pair.RunUntilSynced();
            await Pair.RunTicksSync(2);
            await Client.WaitAssertion(() =>
            {
                var manager = Client.System<ParticleSystem>();
                var active = manager.GetEmitters().Where(e => e.MapCoords.MapId == map.MapId && e.LiveCount > 0)
                    .Select(e => e.Proto.ID).ToArray();
                Assert.That(active, Is.EqualTo(emitter == null ? Array.Empty<string>() : new[] { emitter }));
                Assert.That(Count(map.MapId, Shape.Streak) > 0, Is.EqualTo(sparks));
                Assert.That(Count(map.MapId, Shape.Chip) > 0, Is.EqualTo(chips));
                Assert.That(Count(map.MapId, Shape.Cloud) > 0, Is.EqualTo(budget > 0 && emitter == null));
                Assert.That(manager.LiveParticleCount, Is.LessThanOrEqualTo(budget));
                manager.KillAll();
                Assert.That(manager.LiveParticleCount, Is.Zero);
                Assert.That(manager.Combat.LiveCount, Is.Zero);
                Assert.That(Count(map.MapId, Shape.Streak), Is.Zero);
            });
        }
        finally
        {
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
        }
    }

    [Test]
    public async Task BarrageSharesEmitterBudgetAndClearsDelayedParticles()
    {
        const int limit = 64;
        await OverrideCVar(Side.Client, CMUParticleCVars.CMUParticleQuality, 3);
        await OverrideCVar(Side.Client, CMUParticleCVars.CMUParticleGlobalBudget, limit);
        var map = await Pair.CreateTestMap();
        await Client.WaitAssertion(() =>
        {
            var manager = Client.System<ParticleSystem>();
            manager.KillAll();
            var point = new MapCoordinates(0, 0, map.MapId);
            var now = Client.ResolveDependency<IGameTiming>().CurTime.TotalSeconds;
            manager.SpawnEffect("CMUImpactSmoke", point);
            Assert.That(manager.LiveParticleCount, Is.Positive);
            for (var i = 0; i < 100; i++)
            {
                manager.Combat.Impact(point, CMUImpactSurface.Metal, 0, now);
                manager.Combat.Explosion(point, 9, now, true);
                manager.SpawnEffect("CMUImpactDebrisSparks", point);
                Assert.That(manager.LiveParticleCount, Is.LessThanOrEqualTo(limit));
            }

            Assert.That(manager.Combat.LiveCount, Is.Positive);
            Assert.That(manager.LiveParticleCount, Is.EqualTo(limit));
            manager.KillAll();
            Assert.That(manager.GetEmitters(), Is.Empty);
            for (var i = 0; i < Capacity; i++)
                Assert.That(manager.Combat.TrySample(i, now + .5, map.MapId, out _), Is.False);
        });
    }

    [Test]
    public async Task PredictedShooterReceivesNoEchoAndSmallExplosionKeepsItsTier()
    {
        var map = await Pair.CreateTestMap();
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var shooter = SEntMan.SpawnEntity("CMMobHuman", map.GridCoords.Offset(Vector2.UnitY));
                Server.PlayerMan.SetAttachedEntity(session, shooter);
            });
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() => Client.System<ParticleSystem>().KillAll());
            await Server.WaitAssertion(() =>
            {
                var wall = SEntMan.SpawnEntity("CMWallMetal", map.GridCoords);
                var bullet = SEntMan.SpawnEntity("RMCBulletSentry", map.GridCoords);
                SEntMan.EnsureComponent<PredictedProjectileServerComponent>(bullet).Shooter = session;
                Server.System<SharedPhysicsSystem>().SetLinearVelocity(bullet, new Vector2(20, 0));
                Server.System<SharedProjectileSystem>().ProjectileCollide(
                    (bullet, SEntMan.GetComponent<ProjectileComponent>(bullet), SEntMan.GetComponent<PhysicsComponent>(bullet)), wall);
            });
            await Pair.RunUntilSynced();
            await Pair.RunTicksSync(2);
            await Client.WaitAssertion(() =>
            {
                Assert.That(Count(map.MapId, Shape.Streak), Is.Zero);
                Assert.That(Count(map.MapId, Shape.Cloud), Is.Zero);
            });

            await Server.WaitAssertion(() => Server.System<ExplosionSystem>().QueueExplosion(
                new MapCoordinates(3, 0, map.MapId), "RMC", 15f, 5f, 4f, null));
            await Pair.RunUntilSynced();
            await Pair.RunTicksSync(3);
            await Client.WaitAssertion(() =>
            {
                Assert.That(Count(map.MapId, Shape.Blast), Is.Zero);
                Assert.That(Count(map.MapId, Shape.Pressure), Is.Zero);
                Assert.That(Client.System<ParticleSystem>().GetEmitters()
                    .Any(e => e.MapCoords.MapId == map.MapId && e.Proto.ID == "CMUExplosionSmokeTiny"), Is.True);
            });
        }
        finally
        {
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
        }
    }

    [Test]
    public async Task WallImpactAndBlastReachTheClient()
    {
        await Client.WaitAssertion(() =>
        {
            var prototypes = Client.ResolveDependency<IPrototypeManager>();
            using var cover = prototypes.Index<ShaderPrototype>("CMUShelter").InstanceUnique();
            using var rain = prototypes.Index<ShaderPrototype>("CMUPrecipitation").InstanceUnique();
            using var dust = prototypes.Index<ShaderPrototype>("CMUCombatDust").InstanceUnique();
            using var heat = prototypes.Index<ShaderPrototype>("CMUCombatHeat").InstanceUnique();
        });

        var map = await Pair.CreateTestMap();
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        try
        {
            await Server.WaitAssertion(() =>
            {
                var listener = SEntMan.SpawnEntity("CMMobHuman", map.GridCoords);
                Server.PlayerMan.SetAttachedEntity(session, listener);
            });
            await Pair.RunUntilSynced();
            await Server.WaitAssertion(() =>
            {
                var wall = SEntMan.SpawnEntity("CMWallMetal", map.GridCoords);
                var round = SEntMan.SpawnEntity("RMCBulletSentry", map.GridCoords);
                Server.System<SharedPhysicsSystem>().SetLinearVelocity(round, new Vector2(20, 0));
                Server.System<SharedProjectileSystem>().ProjectileCollide(
                    (round, SEntMan.GetComponent<ProjectileComponent>(round), SEntMan.GetComponent<PhysicsComponent>(round)), wall);
            });
            await Check(Shape.Streak);
            await Server.WaitAssertion(() =>
                Server.System<ExplosionSystem>().QueueExplosion(new MapCoordinates(3, 0, map.MapId), "RMC", 200f, 5f, 12f, null));
            await Check(Shape.Blast);
        }
        finally
        {
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
        }

        async Task Check(Shape expected)
        {
            await Pair.RunUntilSynced();
            await Pair.RunTicksSync(4);
            await Client.WaitAssertion(() =>
            {
                Assert.That(Count(map.MapId, expected), Is.Positive);
            });
        }
    }
}
