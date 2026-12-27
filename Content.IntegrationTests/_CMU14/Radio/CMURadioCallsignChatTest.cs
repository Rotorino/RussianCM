using Content.IntegrationTests.CMU14.Chat;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Radio;
using Content.Server.Radio.EntitySystems;
using Content.Shared.CMU14.Callsigns;
using Content.Shared.CMU14.Radio;
using Content.Shared.CMU14.Threats.Mobs.CLF;
using Content.Shared.Radio;
using Content.Shared.Radio.Components;
using Robust.Shared.GameObjects;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.Radio;

[TestFixture]
public sealed class CMURadioCallsignChatTest : GameTest
{
    [Test]
    public async Task MilitaryPoliceShowsOnlyTheOnAirCallsign()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var speaker = SEntMan.SpawnAtPosition(null, map.GridCoords);
            var radio = SEntMan.SpawnAtPosition(null, map.GridCoords);
            var receiver = SEntMan.SpawnAtPosition(null, map.GridCoords);
            try
            {
                const string name = "Private name";
                const string callsign = "ХАОС 05-3";
                const string station = "ЗВЕНО 01";
                const string body = "Сотрудника ВП ко входу в бриг.";
                SEntMan.System<MetaDataSystem>().SetEntityName(speaker, name);
                var sign = SEntMan.AddComponent<AU14CallsignComponent>(speaker);
                sign.Faction = "govfor";
                sign.Callsign = callsign;

                // Keep the receiver in range without building a relay tower on the test map.
                SEntMan.AddComponent<CMUClearRadioTransmissionComponent>(radio);
                SEntMan.AddComponent<TelecomExemptComponent>(radio);
                var active = SEntMan.AddComponent<ActiveRadioComponent>(receiver);
                active.Channels.Add("radioGovforMILP");
                active.Channels.Add("Colony");
                var probe = SEntMan.AddComponent<CMURadioEmoteProbeComponent>(receiver);
                var system = Server.System<RadioSystem>();

                string Send(string channel)
                {
                    probe.Wrapped.Clear();
                    system.SendRadioMessage(speaker, body, SProtoMan.Index<RadioChannelPrototype>(channel), radio);
                    Assert.That(probe.Wrapped, Has.Count.EqualTo(1));
                    var line = FormattedMessage.FromMarkupOrThrow(probe.Wrapped[0]).ToString();
                    Assert.That(line, Does.Contain(body).And.Not.Contain(name));
                    return line;
                }

                Assert.That(Send("radioGovforMILP"), Does.Contain(callsign));
                Assert.That(Send("Colony"), Does.Not.Contain(callsign));

                var pack = SEntMan.AddComponent<ANPRCRadioComponent>(radio);
                pack.Callsign = station;
                pack.NameMaskActive = true;
                SEntMan.AddComponent<WearingANPRCComponent>(speaker).Radio = radio;
                Assert.That(Send("radioGovforMILP"), Does.Contain(station).And.Not.Contain(callsign));

                pack.NameMaskActive = false;
                SEntMan.AddComponent<CLFMemberComponent>(speaker);
                sign.Faction = "clf";
                Assert.That(Send("radioGovforMILP"), Does.Not.Contain(callsign).And.Not.Contain(station));
            }
            finally
            {
                SEntMan.DeleteEntity(speaker);
                SEntMan.DeleteEntity(radio);
                SEntMan.DeleteEntity(receiver);
            }
        });
    }
}
