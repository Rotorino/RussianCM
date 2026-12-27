using Content.Server._RMC14.DonorGhosts;
using Content.Server.GameTicking;
using Content.Shared._RMC14.DonorGhosts;
using Content.Shared.CMU14.Ghost;
using Robust.Server.Console;
using Robust.Shared.GameObjects;

namespace Content.IntegrationTests.Tests.Minds;

public sealed partial class MindTests
{
    [Test]
    public async Task CMUAdmiralKeepsAdminObserver()
    {
        var pair = await SetupPair();
        var server = pair.Server;
        var player = pair.Player!;
        await BecomeGhost(pair);
        var skin = RMCDonorGhostCVars.GhostSkin;
        var previous = pair.Client.CfgMan.GetCVar(skin);
        try
        {
            await pair.Client.WaitPost(() => pair.Client.CfgMan.SetCVar(skin, "CMUAdmiralIvory"));
            await pair.RunTicksSync(10);
            await server.WaitAssertion(() =>
            {
                var skins = server.EntMan.System<RMCDonorGhostSystem>();
                Assert.That(skins.GetObserverPrototype(player.UserId).Id, Is.EqualTo("CMUAdmiralIvoryObserver"));
                server.ResolveDependency<IServerConsoleHost>().ExecuteCommand(player, "aghost");
            });
            await pair.RunTicksSync(5);
            await server.WaitAssertion(() =>
            {
                var ghost = player.AttachedEntity!.Value;
                var entities = server.EntMan;
                Assert.That(entities.GetComponent<MetaDataComponent>(ghost).EntityPrototype!.ID,
                    Is.EqualTo(GameTicker.AdminObserverPrototypeName.Id));
                Assert.That(entities.GetComponent<CMUAdminGhostSkinComponent>(ghost).Skin.Id,
                    Is.EqualTo("CMUAdmiralIvory"));
                Assert.That(entities.HasComponent<CMUGhostAppearanceComponent>(ghost), Is.False);
            });
        }
        finally
        {
            await pair.Client.WaitPost(() => pair.Client.CfgMan.SetCVar(skin, previous));
            await pair.RunTicksSync(5);
        }
    }
}
