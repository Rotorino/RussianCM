using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Lock.Visualizers;
using Content.Client.Storage.Visualizers;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Labels;
using Content.Shared.Storage.Components;
using Robust.Client.GameObjects;
using System.Linq;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DWoodenCabinetTest : GameTest
{
    [TestCase("CMFilingCabinet", "CMU3DFilingCabinet")]
    [TestCase("CMFilingCabinetTallWood", "CMU3DMapTallWoodFilingCabinet")]
    [TestCase("CMFilingCabinetChestWood", "CMU3DMapWoodFilingChest")]
    public async Task FilingDrawerFollowsStorageAppearance(string prototype, string modelId)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var appearance = Client.System<AppearanceSystem>();
                foreach (var state in new[] {SharedBagState.Closed, SharedBagState.Open, SharedBagState.Closed})
                {
                    appearance.SetData(uid, SharedBagOpenVisuals.BagState, state);
                    appearance.OnChangeData(uid, sprite);
                    var key = model.ReferenceState + (state == SharedBagState.Open ? "-open" : "");
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out _), Is.True);
                    Assert.That(parts, Is.SameAs(model.SpriteStates[key].Frames[0].Parts));
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [TestCase("RMCCabinetBase", "CMU3DMapWoodenCabinet")]
    [TestCase("RMCCabinet", "CMU3DMapLockableWoodenCabinet")]
    [TestCase("CMLockerCE", "CMU3DMapStaffLockerCMLockerCE")]
    [TestCase("CMLockerResearcher", "CMU3DMapStaffLockerCMLockerResearcher")]
    [TestCase("CMLockerSEA", "CMU3DMapStaffLockerCMLockerSEA")]
    [TestCase("CMLockerWarden", "CMU3DMapStaffLockerCMLockerWarden")]
    [TestCase("RMCLockerDetective", "CMU3DMapStaffLockerRMCLockerDetective")]
    [TestCase("RMCLockerHydro", "CMU3DMapStaffLockerRMCLockerHydro")]
    [TestCase("RMCLockerResearchDirector", "CMU3DMapStaffLockerRMCLockerResearchDirector")]
    [TestCase("CMLockerEngineer", "CMU3DMapEngineeringLocker")]
    [TestCase("RMCLockerTSEPA", "CMU3DMapTSEPALocker")]
    [TestCase("CMLockerHydroResearch", "CMU3DMapHydroResearchLocker")]
    [TestCase("LockerSalvageSpecialist", "CMU3DMapSalvageLocker")]
    [TestCase("LockerSalvageSpecialistFilledHardsuit", "CMU3DMapSalvageLocker")]
    [TestCase("CMWardrobePurple", "CMU3DMapWardrobePurple")]
    [TestCase("CMClosetBioSecurityFilled", "CMU3DMapWardrobeBioSecurity")]
    [TestCase("CMClosetBomb", "CMU3DMapWardrobeBombsuit")]
    [TestCase("RMCCrateConstruction", "CMU3DMapStorageCrateConstruction")]
    [TestCase("RMCCrateMedical", "CMU3DMapStorageCrateMedical")]
    [TestCase("RMCCrateInternals", "CMU3DMapStorageCrateOxygen")]
    [TestCase("RMCCrateRadiation", "CMU3DMapStorageCrateRadioactive")]
    [TestCase("CrateGenericSteel", "CMU3DMapStorageCrateGeneric")]
    [TestCase("CrateFreezer", "CMU3DMapStorageCrateFreezer")]
    [TestCase("RMCCrateSecureWeYa", "CMU3DMapStorageCrateSecureWeYa")]
    [TestCase("RMCCrateSecureHydro", "CMU3DMapStorageCrateSecureHydro")]
    [TestCase("RMCCrateScience", "CMU3DMapStorageCrateScience")]
    [TestCase("RMCCrateHydro", "CMU3DMapStorageCrateHydro")]
    [TestCase("RMCCratePlastic", "CMU3DMapStorageCratePlastic")]
    [TestCase("CMCoffin", "CMU3DMapCMCoffin")]
    [TestCase("CMCoffinMarine", "CMU3DMapCMCoffinMarine")]
    [TestCase("CMCoffinPred", "CMU3DMapCMCoffinPred")]
    [TestCase("CrateStoneGrave", "CMU3DPlanetStoneGrave")]
    [TestCase("CrateWoodenGrave", "CMU3DPlanetWoodenGrave")]
    public async Task CabinetFollowsVisibleLayers(string prototype, string modelId)
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var uid = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var sprites = Client.System<SpriteSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var model = CProtoMan.Index<CMU3DModelPrototype>(modelId);
                if (prototype is "CrateGenericSteel" or "CrateFreezer")
                {
                    var appearance = Client.System<AppearanceSystem>();
                    foreach (var occupied in new[] { false, true, false })
                    {
                        appearance.SetData(uid, PaperLabelVisuals.HasLabel, occupied);
                        appearance.OnChangeData(uid, sprite);
                        Assert.That(scene.TryWoodenCabinet(uid, sprite, model, out _, out _), Is.EqualTo(!occupied));
                    }
                }
                var salvage = modelId == "CMU3DMapSalvageLocker";
                var lockableCrate = prototype is "RMCCrateSecureHydro" or "RMCCrateSecureWeYa";
                var secure = lockableCrate || salvage || modelId.StartsWith("CMU3DMapStaffLocker", StringComparison.Ordinal) || prototype is "RMCCabinet" or "CMLockerEngineer" or "CMLockerHydroResearch" or "RMCLockerTSEPA";
                if (CMU3DLiveSceneSystem.BurialGrave(modelId))
                    sprites.LayerSetVisible((uid, sprite), 2, false); // Empty paper slot after appearance update.
                foreach (var state in secure ? new[] { "locked", "unlocked", "open" } : new[] { "closed", "open" })
                {
                    var door = state == "open" ? (salvage ? "mining_open" : "open") : (salvage ? "mining_door" : "closed");
                    if (lockableCrate)
                    {
                        var appearance = Client.System<AppearanceSystem>();
                        appearance.SetData(uid, Content.Shared.Lock.LockVisuals.Locked, state == "locked");
                        appearance.SetData(uid, Content.Shared.Storage.StorageVisuals.Open, state == "open");
                        appearance.OnChangeData(uid, sprite);
                    }
                    else
                        sprites.LayerSetRsiState((uid, sprite), StorageVisualLayers.Door, door);
                    if (secure && !lockableCrate)
                    {
                        sprites.LayerSetVisible((uid, sprite), LockVisualLayers.Lock, state != "open");
                        if (state != "open")
                            sprites.LayerSetRsiState((uid, sprite), LockVisualLayers.Lock, state);
                    }
                    Assert.That(scene.TryWoodenCabinet(uid, sprite, model, out var parts, out var key), Is.True);
                    Assert.That(key, Is.EqualTo((state == "open" ? door : state) + ":0"));
                    if (salvage && state != "open")
                    {
                        // Closest of the six mapped stools, rotated a quarter turn.
                        var stool = CProtoMan.Index<CMU3DModelPrototype>("CMU3DStool");
                        var seatEdge = -.4949112f + stool.Parts.Max(p => -p.Min.X);
                        Assert.That(parts.Min(p => p.Min.Y) - seatEdge, Is.GreaterThan(.004f));
                    }
                    if (CMU3DLiveSceneSystem.StorageCrate(modelId))
                    {
                        var surfaces = new System.Collections.Generic.List<CMU3DSceneSurface>();
                        CMU3DScenePlacement.CollectSurfaces(model, uid, default, 0, surfaces, parts);
                        var log = CProtoMan.Index<CMU3DModelPrototype>("CMU3DPlanetTowercapLog");
                        var offset = CMU3DScenePlacement.Offset(log, EntityUid.Invalid, default, surfaces);
                        var rim = parts.Single(p => p.Label == "Front lip");
                        Assert.That(offset, Is.EqualTo(state == "open" ? rim.Max.Z + .002f : 0f).Within(.00001f));
                        var compactProp = new CMU3DModelPrototype { Placement = "surface" };
                        compactProp.Parts.Add(new CMU3DModelPart { Min = new(-.05f, -.05f, 0), Max = new(.05f, .05f, .1f) });
                        var wellOffset = CMU3DScenePlacement.Offset(compactProp, EntityUid.Invalid, default, surfaces);
                        Assert.That(wellOffset, Is.EqualTo(state == "open" ? .037f : 0f).Within(.00001f));
                    }
                }
                if (CMU3DLiveSceneSystem.CoffinCase(modelId))
                    sprites.LayerSetColor((uid, sprite), StorageVisualLayers.Door, Color.Black);
                else
                    sprites.LayerSetVisible((uid, sprite), secure && !lockableCrate ? 3 : 2, true); // Weld or paper overlay.
                Assert.That(scene.TryWoodenCabinet(uid, sprite, model, out _, out _), Is.False);
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
