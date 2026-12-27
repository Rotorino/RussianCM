ent-CMUHybrisaMachineryComputerHybrisaMiscSlotmachine = слот-машина
    .desc = Игровой автомат. Вставьте доллары, дёрните рычаг и собирайте комбинации на линиях, как в покере.

ent-CMUSlotMachinePrivate = {ent-CMUHybrisaMachineryComputerHybrisaMiscSlotmachine}
    .desc = { ent-CMUHybrisaMachineryComputerHybrisaMiscSlotmachine.desc }
    .suffix = Можно присвоить

ent-CMUSlotMachinePrivateFlatpack = упакованная слот-машина
    .desc = Компактно собранная слот-машина. Член банды может собрать её мультитулом.

cmu-slot-machine-title = Слот-машина
cmu-slot-machine-unpowered = {CAPITALIZE(THE($machine))} обесточена!
cmu-slot-machine-already-spinning = {CAPITALIZE(THE($machine))} уже крутится!
cmu-slot-machine-insufficient = {CAPITALIZE(THE($machine))} мигает: недостаточно средств!
cmu-slot-machine-cash-inserted = Внесено ${$amount}.
cmu-slot-machine-pull = {CAPITALIZE(THE($user))} дёргает рычаг, и {THE($machine)} начинает крутиться!
cmu-slot-machine-win = {CAPITALIZE(THE($machine))} звенит: {$hand}! Фишки {$chips} × множитель {$mult}, выигрыш ${$amount}!
cmu-slot-machine-jackpot = {CAPITALIZE(THE($machine))} объявляет: «ДЖЕКПОТ! Ваш выигрыш: ${$amount}!»
cmu-slot-machine-lose = Не повезло!
cmu-slot-machine-cash-out = Забрать деньги
cmu-slot-machine-spin = КРУТИТЬ (${$price})
cmu-slot-machine-spin-unpowered = НЕТ ПИТАНИЯ

cmu-slot-machine-ui-jackpot = Джекпот: ${$amount}
cmu-slot-machine-ui-balance = Баланс: ${$amount}
cmu-slot-machine-ui-pool = Призовой фонд: ${$amount}
cmu-slot-machine-ui-stats = Игр: {$plays}, джекпотов: {$jackpots}
cmu-slot-machine-ui-spinning = Крутится...
cmu-slot-machine-ui-ready = Внесите доллары
cmu-slot-machine-ui-line = Линия {$line}: {$chips} × {$mult}
cmu-slot-machine-ui-lines = Сыграло линий: {$count}, очков: {$score}
cmu-slot-machine-ui-payout = + ${$amount}
cmu-slot-machine-ui-jackpot-hit = ДЖЕКПОТ!
cmu-slot-machine-ui-hands = Комбинации
cmu-slot-machine-ui-symbols = Символы
cmu-slot-machine-ui-rules = Пять линий: 3 ряда и 2 «галочки». Очки = фишки × множитель. Выплата растёт с ценой спина и падает с делителем {$divisor}. Пять семёрок в среднем ряду дают джекпот.

cmu-slot-hand-five = Пять в ряд
cmu-slot-hand-four = Каре
cmu-slot-hand-full-house = Фулл-хаус
cmu-slot-hand-flush = Флеш
cmu-slot-hand-three = Тройка
cmu-slot-hand-none = Не повезло

cmu-slot-symbol-lemon = Лимон
cmu-slot-symbol-star = Звезда
cmu-slot-symbol-bomb = Бомба
cmu-slot-symbol-biohazard = Биоугроза
cmu-slot-symbol-gold = Золото
cmu-slot-symbol-diamond = Алмаз
cmu-slot-symbol-apple = Яблоко
cmu-slot-symbol-seven = Семёрка
cmu-slot-symbol-dollar = Доллар

cmu-slot-machine-panel-closed = Техническая панель закрыта на винты.
cmu-slot-machine-panel-opened = Вы откручиваете техническую панель.
cmu-slot-machine-panel-closed-now = Вы прикручиваете техническую панель.
cmu-slot-machine-already-hacked = Барабаны уже подкручены.
cmu-slot-machine-hacked = Вы копаетесь в контроллере барабанов. Шансы стали заметно приятнее.
cmu-slot-machine-hack-reset = Вы сбрасываете контроллер барабанов.
cmu-slot-machine-not-owner = Эта машина вам не принадлежит.
cmu-slot-machine-claimed = Вы оформляете машину на своё имя.
cmu-slot-machine-deposit-no-cash = Возьмите в руку деньги, которые хотите добавить в джекпот.
cmu-slot-machine-deposit = В джекпот добавлено ${$amount}.

cmu-slot-machine-owner-controls = Управление слот-машиной
cmu-slot-machine-owner-title = Управление слот-машиной
cmu-slot-machine-owner-claim = Присвоить
cmu-slot-machine-owner-colony = Принадлежит администрации колонии.
cmu-slot-machine-owner-unclaimed = Ничей. Член банды из колонии или Нероида может присвоить эту машину.
cmu-slot-machine-owner-private = Владелец: {$name}.
cmu-slot-machine-owner-price = Цена спина ($):
cmu-slot-machine-owner-set = Задать
cmu-slot-machine-owner-deposit = Добавить деньги из руки в джекпот
cmu-slot-machine-owner-hacked = В контроллер барабанов кто-то вмешался!
cmu-slot-machine-owner-not-hacked = Контроллер барабанов не тронут.
cmu-slot-machine-owner-reset-hack = Сбросить контроллер
cmu-slot-machine-owner-symbols = Символы
cmu-slot-machine-owner-keep-picture = Оставить картинку
cmu-slot-machine-owner-name = Название символа
cmu-slot-machine-owner-chips = Фишки:
cmu-slot-machine-owner-apply = Применить
cmu-slot-machine-owner-jackpot-symbol = Пять таких символов в среднем ряду дают джекпот.
cmu-slot-machine-examine-panel-open = [color=yellow]Техническая панель откручена, виден контроллер барабанов.[/color]
cmu-slot-machine-deposit-pool = В призовой фонд добавлено ${$amount}.
cmu-slot-machine-withdraw = Вы забираете из машины ${$amount}.
cmu-slot-machine-relinquished = Вы отказываетесь от владения машиной.
cmu-slot-machine-owner-deposit-pool = Добавить деньги из руки в призовой фонд
cmu-slot-machine-owner-withdraw = Забрать все деньги
cmu-slot-machine-owner-withdraw-amount = Забрать все деньги (${$amount})
cmu-slot-machine-owner-relinquish = Отказаться от владения

cmu-flatpack-restricted = Вы не знаете, как собрать этот комплект.
cmu-slot-machine-examine = Спин стоит ${$price}. Кредит: ${$balance}. Бонус джекпота: ${$jackpot}. Выплата растёт с ценой спина и падает с делителем {$divisor}. Используйте машину, чтобы крутить, или щёлкните правой кнопкой, чтобы забрать деньги.
cmu-slot-machine-points-per-dollar = Делитель выплат (10-100)
cmu-slot-machine-jackpot-percent = Выплата джекпота (0-100%)
cmu-slot-machine-search = Найти игрока по имени
cmu-slot-machine-ledger-total = Всего по машине: спинов {$spins}, джекпотов {$jackpots}, поставлено ${$wagered}, выплачено ${$paid}
cmu-slot-machine-ledger-player = {$name}: спинов {$spins}, джекпотов {$jackpots}, поставлено ${$wagered}, выплачено ${$paid}, итог ${$net}
cmu-slot-machine-no-players = Игроки не найдены.
