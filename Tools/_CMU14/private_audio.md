# Приватное аудио RussianCM

Оригиналы хранятся в закрытом [RussianCM-Audio](https://github.com/Russian-Colonial-Marines/RussianCM-Audio), ветка `main`. В репозитории игры остаются звуковые заглушки. Любой игрок может извлечь записи из готового клиента. Включайте только файлы, которые можно распространять в составе игры.

## Подготовка библиотеки

1. Сохраните записи в `Resources/Audio/_CMU14/Private/` закрытого репозитория. Подкаталоги, имена и регистр должны в точности совпадать с `Content.CMU/Resources/Audio/CMU14/Private/` в игре. Для нового пути добавьте в игру соответствующую тихую заглушку. Храните сведения об источниках в файлах `.source` рядом с записями.
2. Установите зависимости в виртуальном окружении. Из корня игры запустите проверку, указав путь к локальной копии библиотеки.

   ```sh
   python -m pip install --only-binary=:all: soundfile==0.13.1 PyYAML==6.0.3
   python Tools/_CMU14/private_audio.py check ../RussianCM-Audio
   python -m unittest discover -s Tools/_CMU14 -p test_private_audio.py
   ```

3. Исправьте пропуски, лишние пути, неподдерживаемые форматы и тихие или повреждённые записи до обновления `main`. Проверка читает все записи целиком. Она не устанавливает, соответствует ли содержимое названию песни.
4. В Actions **репозитория игры** задайте секрет `AUDIO_REPO_TOKEN`. Подойдёт fine-grained token с доступом только к RussianCM-Audio и разрешением `Contents: Read-only`. Для всех вариантов публикации используйте секрет уровня репозитория.

## Выпуск

Publish, Fast Publish и штатная сборка Publish Test Merge фиксируют SHA библиотеки один раз. В каждом задании сборки подстановка выполняется перед запуском Content.Packaging. Если токен отсутствует или проверка провалилась, выпуск с приватным аудио останавливается. Для намеренного выпуска с заглушками выберите `skip_private_audio` при запуске. Обычным локальным сборкам и тестам игры доступ к библиотеке не нужен.

Уже опубликованный SHA игры повторно не публикуется. После изменения одной библиотеки нужен новый коммит игры для следующего выпуска. Сторонний сборщик, включаемый через `CMU_USE_PRIVATE_BUILDER`, управляет своей библиотекой сам и получает только флаг `--require-audio`.

## Локальная приёмка

Для `stage` используйте отдельную одноразовую копию игры. Команда заменяет отслеживаемые заглушки настоящими файлами. Не коммитьте это дерево. Сохраняйте манифест вне дерева и каталога `release`.

```sh
python Tools/_CMU14/private_audio.py stage ../RussianCM-Audio --manifest ../audio.json
dotnet run --project Content.Packaging -c Release -- client
python Tools/_CMU14/private_audio.py verify ../audio.json release/SS14.Client.zip
dotnet run --project Content.Packaging -c Release -- server --platform linux-x64 --no-wipe-release
python Tools/_CMU14/private_audio.py verify ../audio.json release/SS14.Server_linux-x64.zip
```

Для клиента сверяются имена и SHA-256 каждой записи. Для сервера проверяются идентификаторы и длительности в `Resources/Prototypes/_audio_metadata.yml` с допуском в одну миллисекунду. Движок исключает сами звуковые файлы из серверного архива.
