using Content.IntegrationTests.Fixtures;
using Content.Server._RMC14.Chat.Chat;
using Robust.Shared.Localization; // RuMC edit

namespace Content.IntegrationTests.CMU14.Chat;

public sealed class CMUChatSanitizeTest : GameTest
{
    [Test]
    public async Task XenoVocabularyOnlyReplacesXenoSpeech()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var chat = Server.System<CMChatSystem>();
            var marine = SEntMan.SpawnAttachedTo("CMMobHuman", map.GridCoords);
            var xeno = SEntMan.SpawnAttachedTo("CMXenoDrone", map.GridCoords);
            static string Capitalize(string word) => char.ToUpperInvariant(word[0]) + word[1..];

            var message = string.Join(", ",
                Capitalize(Loc.GetString("cm-chatsan-word-sniper")),
                Loc.GetString("cm-chatsan-word-synth"),
                Loc.GetString("cm-chatsan-word-medic"),
                Loc.GetString("cm-chatsan-word-m34"),
                Loc.GetString("cm-chatsan-word-m54"),
                Loc.GetString("cm-chatsan-word-radio"),
                Loc.GetString("cm-chatsan-word-carp"),
                Loc.GetString("cm-chatsan-word-parasites"),
                Loc.GetString("cm-chatsan-word-hiveys"));
            var expected = string.Join(", ",
                Capitalize(Loc.GetString("cm-chatsan-replacement-sniper")),
                Loc.GetString("cm-chatsan-replacement-synth"),
                Loc.GetString("cm-chatsan-replacement-medic"),
                Loc.GetString("cm-chatsan-replacement-m34"),
                Loc.GetString("cm-chatsan-word-replacement-m54"),
                Loc.GetString("cm-chatsan-replacement-console"),
                Loc.GetString("cm-chatsan-replacement-fish"),
                Loc.GetString("cm-chatsan-replacement-parasites"),
                Loc.GetString("cm-chatsan-word-replacement-hiveys"));
            Assert.That(chat.SanitizeMessageReplaceWords(marine, message), Is.EqualTo(message));
            Assert.That(chat.SanitizeMessageReplaceWords(xeno, message), Is.EqualTo(expected));
        });
    }

    [Test]
    public async Task AdminReferencesSurviveFactionReplacements()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var chat = Server.System<CMChatSystem>();
            var marine = SEntMan.SpawnAttachedTo("CMMobHuman", map.GridCoords);
            var xeno = SEntMan.SpawnAttachedTo("CMXenoDrone", map.GridCoords);
            // RuMC edit start: words from the current locale
            var message = $"Admins, admin, admins, {Loc.GetString("cm-chatsan-word-eorg-marine")}";
            Assert.That(chat.SanitizeMessageReplaceWords(marine, message), Is.EqualTo($"Admins, admin, admins, {Loc.GetString("cm-chatsan-replacement-eorg-marine")}"));
            Assert.That(chat.SanitizeMessageReplaceWords(xeno, message), Is.EqualTo($"Admins, admin, admins, {Loc.GetString("cm-chatsan-replacement-eorg-xeno")}"));
            // RuMC edit end
        });
    }
}
