# Chat window radio wrap (prefix and postfix)
# CMU14 Radio Begin: identify only transmissions with a callsign.
# chat-radio-message-wrap = [color={ $color }]{ $channel }: [font={ $fontType } size={ $fontSize }][BubbleHeader]{ $name }[/BubbleHeader] { $verb}, "{ $message }"[/font][/color]
# chat-radio-message-wrap-bold = [color={ $color }]{ $channel }: [font={ $fontType } size={ $fontSize }][BubbleHeader]{ $name }[/BubbleHeader] { $verb}, [bold]"{ $message }"[/bold][/font][/color]
chat-radio-message-wrap = [color={ $color }]{ $channel }: [font={ $fontType } size={ $fontSize }]"{ $message }"[/font][/color]
chat-radio-message-wrap-bold = [color={ $color }]{ $channel }: [font={ $fontType } size={ $fontSize }][bold]"{ $message }"[/bold][/font][/color]
cmu-chat-radio-callsign-wrap = [color={ $color }]{ $channel }: [font={ $fontType } size={ $fontSize }][bold]{ $name }[/bold] { $verb }, "{ $message }"[/font][/color]
cmu-chat-radio-callsign-wrap-bold = [color={ $color }]{ $channel }: [font={ $fontType } size={ $fontSize }][bold]{ $name }[/bold] { $verb }, [bold]"{ $message }"[/bold][/font][/color]
# CMU14 End

examine-headset-default-channel = Канал по умолчанию этой гарнитуры [color={ $color }]{ $channel }[/color].

chat-radio-common = Общий
chat-radio-centcom = Центком
chat-radio-command = Командный
chat-radio-engineering = Инженерный
chat-radio-medical = Медицинский
chat-radio-science = Научный
chat-radio-security = Безопасность
chat-radio-service = Сервис
chat-radio-supply = Снабжение
chat-radio-syndicate = Синдикат
chat-radio-freelance = Фриланс

# not headset but whatever
chat-radio-handheld = Портативный
chat-radio-binary = Двоичный
chat-radio-xenoborg = Ксеноборг
chat-radio-mothership = Материнский корабль
