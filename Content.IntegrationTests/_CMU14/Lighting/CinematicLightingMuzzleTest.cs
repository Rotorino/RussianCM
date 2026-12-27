using System.Numerics;
using Content.Client.Animations;
using Content.Client.CMU14.Lighting;
using Content.Client.Weapons.Ranged.Systems;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CCVar;
using Content.Shared.Weapons.Ranged.Components;
using Content.Shared.Weapons.Ranged.Systems;
using Robust.Shared.Configuration;
using Robust.Shared.GameObjects;
using Robust.Shared.Maths;
using ClientEye = Robust.Shared.Graphics.Eye;

namespace Content.IntegrationTests.CMU14.Lighting;

[TestFixture]
public sealed class CinematicLightingMuzzleTest : GameTest
{
    [Test]
    public async Task LauncherAndRifleUseLiveBarrelRotationAndRespectFlashSuppression()
    {
        var map = await Pair.CreateTestMap();
        var weapons = new List<NetEntity>();
        await Server.WaitPost(() =>
        {
            Server.PlayerMan.SetAttachedEntity(ServerSession!, map.Grid.Owner);
            foreach (var id in new[] { "RuMCWeaponLauncherRPG32", "RuMCWeaponLauncherDisposable", "RMCWeaponRifleM54C" })
                weapons.Add(SEntMan.GetNetEntity(SEntMan.SpawnEntity(id, map.GridCoords)));
        });
        await Pair.RunUntilSynced();
        await Client.WaitAssertion(() =>
        {
            var config = Client.ResolveDependency<IConfigurationManager>();
            var preset = config.GetCVar(CCVars.CMUCinematicLighting);
            var suppress = config.GetCVar(CCVars.DisableFlashEffect);
            var reducedMotion = config.GetCVar(CCVars.ReducedMotion);
            var transform = CEntMan.System<SharedTransformSystem>();
            var lights = CEntMan.System<SharedPointLightSystem>();
            var reactive = CEntMan.System<CinematicReactiveLightSystem>();
            var system = CEntMan.System<CinematicLightingSystem>();
            var coords = transform.GetMapCoordinates(CEntMan.GetEntity(weapons[0]));
            var eye = new ClientEye { Position = coords };
            var sources = new List<CinematicLightSource>();
            var effect = CEntMan.SpawnEntity("MuzzleFlashEffect", coords);
            try
            {
                config.SetCVar(CCVars.CMUCinematicLighting, 3);
                config.SetCVar(CCVars.DisableFlashEffect, false);
                config.SetCVar(CCVars.ReducedMotion, false);
                var light = lights.EnsureLight(effect);
                GunSystem.ConfigureMuzzleFlashLight(effect, light, lights);
                var radius = light.Radius;
                var power = light.Energy;
                // Exercise the actual cartridge path too. A visible unshaded muzzle
                // sprite alone does not prove that nearby surfaces receive light.
                var m54 = CEntMan.GetEntity(weapons[2]);
                var round = CEntMan.SpawnEntity("CMCartridgeRifle10x24mm", coords);
                var start = CEntMan.GetComponent<TransformComponent>(m54).Coordinates;
                CEntMan.System<SharedGunSystem>().Shoot((m54, CEntMan.GetComponent<GunComponent>(m54)),
                    round, start, start.Offset(Vector2.UnitX * 8f), out _);
                Collect();
                var flash = sources.Single(s => CEntMan.TryGetComponent<TrackUserComponent>(s.Uid, out var track)
                    && track.User == m54);
                Assert.That(flash.Profile.ID, Is.EqualTo("CMUMuzzleFlash"));
                Assert.That(flash.Radius, Is.GreaterThan(1f));
                // Check the direct response one tile away after the first 50 ms.
                var response = flash.Energy * CinematicLightingGeometry.Pulse(0.05f, flash.Profile.PulseDuration)
                    * flash.Profile.Spill / (1f + flash.Profile.Falloff);
                Assert.That(response, Is.GreaterThan(1f));
                CEntMan.DeleteEntity(flash.Uid);
                FireRocket(weapons[0], 37);
                FireRocket(weapons[1], -121);

                transform.SetWorldRotationNoLerp(effect, Angle.FromDegrees(90));
                reactive.MuzzleFlash(effect, CEntMan.GetEntity(weapons[2]));
                Collect();
                var rifle = sources.Single(s => s.Uid == effect);
                var forward = CinematicReactiveLightSystem.MuzzleAxis(rifle);
                Assert.That(Vector3.Distance(forward, Vector3.UnitY), Is.LessThan(0.001f),
                    "A rifle should still emit forwards and have no exhaust.");
                Assert.That(rifle.EmissionPosition, Is.EqualTo(rifle.Position));
                config.SetCVar(CCVars.DisableFlashEffect, true);
                Collect();
                Assert.That(sources.Exists(s => s.Uid == effect), Is.False);
                config.SetCVar(CCVars.DisableFlashEffect, false);
                config.SetCVar(CCVars.ReducedMotion, true);
                Collect();
                Assert.That(sources.Exists(s => s.Uid == effect), Is.False);
                Assert.That(light.Radius, Is.EqualTo(radius));
                Assert.That(light.Energy, Is.EqualTo(power));
            }
            finally
            {
                CEntMan.DeleteEntity(effect);
                config.SetCVar(CCVars.DisableFlashEffect, suppress);
                config.SetCVar(CCVars.ReducedMotion, reducedMotion);
                config.SetCVar(CCVars.CMUCinematicLighting, preset);
            }

            void FireRocket(NetEntity weapon, int degrees)
            {
                var gun = CEntMan.GetEntity(weapon);
                var shell = CEntMan.SpawnEntity("RMCRocketHJRA12AT", coords);
                var from = CEntMan.GetComponent<TransformComponent>(gun).Coordinates;
                var aim = Angle.FromDegrees(degrees).ToVec();
                // These launchers skip projectile prediction, but their real cartridge
                // still creates a tracked flash on the firing client.
                CEntMan.System<SharedGunSystem>().Shoot((gun, CEntMan.GetComponent<GunComponent>(gun)),
                    shell, from, from.Offset(aim * 8f), out _);
                Collect();
                var shot = sources.Single(s => CEntMan.TryGetComponent<TrackUserComponent>(s.Uid, out var track)
                    && track.User == gun);
                var axis = CinematicReactiveLightSystem.MuzzleAxis(shot);
                var jet = new Vector2(axis.X, axis.Y);
                var center = transform.GetWorldPosition(gun);
                var nozzle = shot.EmissionPosition - center;
                var muzzle = shot.Position - center;
                Assert.That(axis.Z, Is.Positive);
                Assert.That(Vector2.Dot(muzzle, aim), Is.Positive, "Muzzle must be ahead of the shooter.");
                Assert.That(Vector2.Dot(nozzle, aim), Is.Negative, "Exhaust must start behind the shooter.");
                // The unwielded launcher receives the unskilled spread penalty. The
                // actual muzzle displacement follows the resolved shot, not the cursor.
                var fired = Vector2.Normalize(muzzle);
                Assert.That(Vector2.Dot(jet, fired), Is.LessThan(-0.99999f),
                    "The dominant jet must oppose the actual shot after recoil.");
                Assert.That(Vector2.Dot(jet, Vector2.Normalize(nozzle)), Is.GreaterThan(0.999f));
                Assert.That(shot.Energy, Is.Positive);
                CEntMan.DeleteEntity(shot.Uid);
            }

            void Collect() => system.CollectSources(coords.MapId,
                Box2.CenteredAround(coords.Position, new Vector2(12)), eye, sources);
        });
        await Server.WaitPost(() =>
        {
            foreach (var weapon in weapons)
                SEntMan.DeleteEntity(SEntMan.GetEntity(weapon));
            Server.PlayerMan.SetAttachedEntity(ServerSession!, null);
        });
    }
}
