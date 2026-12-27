using System.Linq;
using Content.Shared.CCVar;
using Content.Shared.Radio;
using Robust.Client.UserInterface.Controls;
using Robust.Shared.Configuration;
using Robust.Shared.Prototypes;

namespace Content.Client.UserInterface.Systems.Chat.Controls;

public sealed partial class ChannelFilterPopup
{
    private void InitializeRadioKeys()
    {
        RadioKeysButton.ToggleMode = true;
        RadioKeysButton.OnPressed += _ => ShowSettingsPage(RadioKeysPage);
        var config = IoCManager.Resolve<IConfigurationManager>();
        var saved = CMURadioKeys.Read(config.GetCVar(CCVars.CMURadioShortcuts));
        var channels = IoCManager.Resolve<IPrototypeManager>().EnumeratePrototypes<RadioChannelPrototype>()
            .Where(ch => ch.KeyCode != '\0')
            .OrderBy(ch => ch.LocalizedName).ThenBy(ch => ch.ID).ToArray();
        RadioKeysList.AddChild(new Label { Text = Loc.GetString("cmu-radio-key-default") });
        var editor = new BoxContainer { SeparationOverride = 6 };
        var key = new LineEdit
        {
            MinWidth = 60,
            PlaceHolder = Loc.GetString("cmu-radio-key-placeholder"),
            IsValid = s => s.Length == 0 || s.Length == 1 && !char.IsWhiteSpace(s[0]) && !char.IsControl(s[0]),
        };
        var add = new Button { Text = Loc.GetString("cmu-radio-key-add"), Disabled = true };
        editor.AddChild(new Label { Text = ":" });
        editor.AddChild(key);
        editor.AddChild(add);
        RadioKeysList.AddChild(editor);
        var rows = new HashSet<char>();
        void Refresh() => add.Disabled = key.Text.Length != 1 || rows.Contains(char.ToLowerInvariant(key.Text[0]));
        key.OnTextChanged += _ => Refresh();
        add.OnPressed += _ =>
        {
            if (key.Text.Length != 1)
                return;
            AddRow(char.ToLowerInvariant(key.Text[0]));
            key.Text = "";
            Refresh();
        };
        foreach (var existing in saved.Keys.OrderBy(c => c))
            AddRow(existing);

        void AddRow(char shortcut)
        {
            if (!rows.Add(shortcut))
                return;
            var row = new BoxContainer { SeparationOverride = 10 };
            row.AddChild(new Label { Text = $":{shortcut}", MinWidth = 34 });
            var options = new OptionButton { HorizontalExpand = true };
            options.AddItem(Loc.GetString("cmu-radio-key-original"), 0);
            for (var j = 0; j < channels.Length; j++)
            {
                var ch = channels[j];
                options.AddItem($"{ch.LocalizedName}  ({ch.RadioPrefix}{ch.KeyCode})  {ch.Faction}", j + 1);
                if (ch.ID == saved.GetValueOrDefault(shortcut))
                    options.SelectId(j + 1);
            }
            options.OnItemSelected += args =>
            {
                options.SelectId(args.Id);
                if (args.Id == 0)
                    saved.Remove(shortcut);
                else
                    saved[shortcut] = channels[args.Id - 1].ID;
                config.SetCVar(CCVars.CMURadioShortcuts, CMURadioKeys.Write(saved));
            };
            row.AddChild(options);
            var remove = new Button { Text = Loc.GetString("cmu-radio-key-remove") };
            remove.OnPressed += _ =>
            {
                saved.Remove(shortcut);
                config.SetCVar(CCVars.CMURadioShortcuts, CMURadioKeys.Write(saved));
                rows.Remove(shortcut);
                RadioKeysList.RemoveChild(row);
                Refresh();
            };
            row.AddChild(remove);
            RadioKeysList.AddChild(row);
        }
    }
}
