#!/usr/bin/env python3
# -*- coding: utf-8 -*-

'''emulator pre programovaci jazyk comor'''

import os
import re
import decimal
import copy

# definicia farieb
BLUE = '\033[94m'
GREEN = '\033[92m'
ORANGE = '\033[93m'
GRAY = "\033[90m"
RESET = '\033[0m'


_HL_DS_EMPTY                     = 'Zásobník dataStack je prázdny!'
_HL_HS_EMPTY                     = 'Zásobník helpStack je prázdny!'
_HL_BAD_FORMAT                   = 'Zlý formát prvku v dataStack!'
_HL_FILE_NOT_FOUND               = 'Súbor nenájdený!'
_HL_MODULE_NOT_FOUND             = 'Modul nenájdený!'
_HL_UNBALANCED_BRACKETS_EXCESS   = 'Chyba: Nadbytočná uzatváracia zátvorka'
_HL_UNBALANCED_BRACKETS_MISSING  = 'Chyba: Neukončený blok (chýba zátvorka)'

def _toDecimal(x, meno):
   '''konvertuje retazec na Decimal, inak vyhodi vynimku'''
   try:
      return decimal.Decimal(x)
   except decimal.InvalidOperation:
      raise decimal.InvalidOperation(f'{meno}: {_HL_BAD_FORMAT}')

def _toBool(x, meno):
   '''konvertuje retazec True/False na bool, inak vyhodi vynimku'''
   if x == 'True':
      return True
   elif x == 'False':
      return False
   else:
      raise ValueError(f'{meno}: {_HL_BAD_FORMAT}')

def vratToken_my(retazec):
   '''vrati jeden token z programu'''
   token = ''
   zatvoriek = 0
   komentar = False

   retazec = retazec.strip()

   for znak in retazec: #pre kazdy znak v retazci
      if znak == '[' and not komentar: #je to otvaracia zatvorka mimo komentara?
         zatvoriek += 1 #poznaci si otvaraciu zatvorku
         if zatvoriek == 1 and token: #je to otvaracia zatvorka pre nasledujuci token?
            yield token
            token = ''
         token += znak

      elif znak == ']' and not komentar: #je to uzatvaracia zatvorka mimo komentara?
         zatvoriek -= 1
         token += znak
         if zatvoriek == 0: #je to ukoncovacia zatvorka aktualneho tokenu?
            yield token
            token = ''
         elif zatvoriek < 0:
            raise SyntaxError(f']: {_HL_UNBALANCED_BRACKETS_MISSING}') #Vynimka poctu zatvoriek

      elif znak.isspace() and zatvoriek == 0 and not komentar: #je to prazdny znak mimo zatvoriek a komentara?
         if token: #je uz nieco v tokene?
            yield token
            token = ''

      elif ((znak == '#' and not komentar) or (znak == '\n' and komentar)) and zatvoriek == 0: # je to znak zacinajuci komentar alebo znak konca riadku v komentari mimo zatvoriek?
         komentar = not komentar

      else: #je to iny token ako zatvorky, prazdny znak alebo komentar?
         if not komentar: #je to znak mimo komentara?
            token += znak
   else:
      if token:
         yield token

def vratToken(retazec):
   '''Vráti zoznam tokenov z programu. Podporuje komentáre a vnorené bloky [].'''
   retazec = re.sub(r'#.*', '', retazec)
   #surove_tokeny = re.findall(r'\[|\]|\S+', retazec)
   surove_tokeny = re.findall(r'\[|\]|[^\s\[\]]+', retazec)
   
   vysledok = []
   stack_uroven = 0
   aktualny_blok = []

   for t in surove_tokeny:
      if t == '[':
         if stack_uroven > 0:
            aktualny_blok.append(t)
         stack_uroven += 1
      elif t == ']':
         stack_uroven -= 1
         if stack_uroven == 0:
            vysledok.append(f'[{" ".join(aktualny_blok)}]')
            aktualny_blok = []
         elif stack_uroven < 0:
            raise SyntaxError(f'vratToken: {_HL_UNBALANCED_BRACKETS_EXCESS}')
         else:
            aktualny_blok.append(t)
      else:
         if stack_uroven == 0:
            vysledok.append(t)
         else:
            aktualny_blok.append(t)

   if stack_uroven > 0:
      raise SyntaxError(f'vratToken: {_HL_UNBALANCED_BRACKETS_MISSING}')

   return vysledok

class Interpreter:

   _rawSysDictionary = {
      'dup2': '[dup] dip', #zduplikuje druhy najvyssi prvok
      '2dup': '[dup] dip dup [swap] dip', #zduplikuje vrchne dva prvky
      'swap2': '[swap] dip', #vymeni druhy a treti prvok
      '2swap': '[swap] dip swap [[swap] dip swap] dip', #vymeni treti a stvrty prvok s prvym a druhym prvkom
      'drop2': '[drop] dip', #vymaze druhy najvyssi prvok
      '2drop': 'drop drop', #vymaze dva vrchne prvky
      'over2': '[over] dip', #skopiruje treti prvok od vrchu pod prvy prvok
      '2over': '[over] dip swap [over] dip swap', #skopiruje druhy a treti prvok na vrch
      'burry': 'swap over', #skopiruje vrchny prvok pod druhy prvok
      'rold': '[swap] dip swap', #orotuje trojicu vrchnych prvkov smerom nadol
      'rolu': 'swap [swap] dip', #orotuje trojicu vrchnych prvkov smerom nahor
      'flip': 'swap [swap] dip swap', #zmeni poradie vrchnych troch prvkov
      'rep': 'dup [i] dip i', #vyberie a a potom vykona dvakrat a
      'poke': '[[drop] dip] dip swap', #vymaze treti prvok od vrchu a vymeni poradie vrchnych dvoch
      'dip': 'swap wrap cons i', #odstrani b, vykona a a nasledne b da na vrch
      '2dip': '[dip] curry dip', #odstrani c, b, vykona a a nasledne c, b vrati na vrch
      'dip2': 'swap2 dip', #odstrani c, vykona a a nasledne da c na vrch
      'sip': 'over wrap cons i', #skopiruje b, vykona a a ulozi b na vrch
      '2sip': '2over cons wrap cons i i', #skopiruje c, b, vykona a a ulozi c, b na vrch ([i] curry 2over cons swap dip uncons)
      'sip2': 'over2 swap wrap cons i', #skopiruje c, vykona a a ulozi c na vrch ([i] curry 2over cons swap dip uncons drop)
      'sap': 'swap [i] dip i', #vyberie a, b, vykona a, potom vykona b
      'swat': 'swap cons', #pripoji druhy prvok od vrchu na koniec sekvencie
      'unswat': 'reverse uncons reverse', #rozlozi vrchnu sekvenciu na last a rest
      'curry': '[wrap] dip cons', #spoji prvky a a b tak, ze prvok b vlozi v zatvorkach pred prvok a
      '2curry': 'curry curry', #spoji prvky a, b, c tak, ze prvky c, b vlozi v zatvorkach pred a
      'uncurry': 'dup [first i] dip rest', #rozpoji prvky tak, ze prvy prvok sekvencie oddeli od zvysku a odzatvorkuje ho
      'take': 'curry reverse', #spoji dva prvky tak, ze druhy prvok vlozi v zatvorkach na koniec sekvencie
      'cake': 'curry dup reverse', #skombinuje curry a take
      'coup': '[curry] dip dup', #treti prvok vlozi v zatvorkach na zaciatok druhej sekvencie a zduplikuje vrchny prvok
      'bi': '[sip] dip i', #aplikuje b na c a nasledne a na c
      'bi*': '[dip] dip i', #aplikuje b na d a nasledne a na c
      'bi@': 'dup [dip] dip i', #aplikuje a na c a nasledne a na b
      'tri': '[[sip] dip sip] dip i', #aplikuje c na d, nasledne b na d, a nasledne a na d
      'tri*': '[[wrap dip [dip] dip] dip dip] dip i', #aplikuje c na f, nasledne b na e, a nasledne a na d
      'tri@': 'dup dup [[wrap dip [dip] dip] dip dip] dip i', #aplikuje a na d, nasledne a na c a nasledne a na b
      'both':   'bi@ and',
      'either': 'bi@ or',
      'm': 'dup i',
      'z': 'drop i',
      't': 'swap i',
      'w': '[dup] dip i',
      'k': '[drop] dip i',
      'c': '[swap] dip i',
      'b': '[curry] dip i',
      'b\'': 'swap [curry] dip i',
      'd': '[[curry] dip] dip i',
      'l': '[dup curry] dip i',
      'o': '[dup] dip swap [curry] dip i',
      'p': '[swap] dip swap i',
      'q': 'swap [curry] dip i',
      'q\'': 'curry swap i',
      'r': 'swap [swap] dip i',
      's': '[[dup] dip swap [curry] dip] dip i',
      'v': '[swap] dip swap i',
      'e': '[[[[wrap] dip wrap cons] dip cons] dip] dip i',
      'fix': '[dup curry] swap cons dup curry',
      'y': 'fix i',
      'u': 'dup curry over [curry] dip i'
   }

   _userDictionary_orig = {
      'this': {
         'fact': ['[[dup 1 <=] dip swap [2drop 1] [[dup 1 -] dip i *] ifte] y'],
         'fibo': ['[[dup 2 <] dip swap [drop] [[1 - dup 1 -] dip bi@ +] ifte] y'],
         'gcd': ['[[dup 0 =] dip swap [2drop] [[swap over %] dip i] ifte] y'],
         'lcm': ['over over gcd [* abs] dip //'],
         'trin': ['dup [1 +] dip * 2 /']}
   }

   def __init__(self):
      self.debug = False
      self.step_count = 0
      self.level = 0
      self.dataStack = []
      self.helpStack = []
      self.userDictionary = copy.deepcopy(self._userDictionary_orig)
      self.modul = 'this'
      self._coreDictionary = {
         'mov': self.mov,
         'rem': self.rem,
         'dup': self.dup,
         'swap': self.swap,
         'drop': self.drop,
         'over': self.over,
         'wrap': self.wrap,
         'i': self.i,
         's\'': self.sc,
         'j': self.j,
         'j\'': self.jc,
         'cons': self.cons,
         'uncons': self.uncons,
         'first': self.first,
         'last': self.last,
         'rest': self.rest,
         'split': self.split,
         'grup': self.grup,
         'flat': self.flat,
         'cat': self.cat,
         'len': self.len_,
         'reverse': self.reverse,
         '+': self.add,
         '-': self.sub,
         '++': self.inc,
         '--': self.dec,
         'inc': self.inc,
         'dec': self.dec,
         '*': self.mul,
         '**': self.exp,
         '/': self.div,
         '//': self.divint,
         '%': self.mod,
         '/%': self.divmod_,
         'and': self.and_,
         'or': self.or_,
         'not': self.not_,
         'xor': self.xor_,
         'min': self.min_,
         'max': self.max_,
         'abs': self.abs_,
         'sign': self.sign,
         'isnum': self.isnum,
         'isbool': self.isbool,
         'map': self.map_,
         'foldl': self.foldl,
         'foldr': self.foldr,
         'filter': self.filter_,
         'import': self.import_,
         'reload': self.reload_,
         'del': self.del_,
         'reset': self.reset,
         'exist': self.exist,
         'print': self.print_,
         'println': self.println,
         'read': self.read,
         'emptyd': self.emptyd,
         'emptyh': self.emptyh,
         'cleard': self.cleard,
         'clearh': self.clearh,
         'height': self.height,
         'list': self.list_,
         'infra': self.infra,
         'show': self.show,
         '=': self.rovne,
         '!=': self.nerovne,
         '<': self.mensie,
         '>': self.vacsie,
         '<=': self.mensierovne,
         '>=': self.vacsierovne,
         'def': self.define,
         'if': self.if_,
         'ift': self.ift,
         'ifte': self.ifte,
         'while': self.while_,
         'times': self.times,
         'for': self.for_,
         'fors': self.fors,
         'trace': self.trace,
         'notrace': self.notrace,
      }
      
      self._sysDictionary = {kluc: vratToken(hodnota) for kluc, hodnota in self._rawSysDictionary.items()}

   # ================= zasobnikove operacie =================

   def zDS(self):
      '''vyberie vrchny prvok zo zasobnika dataStack'''
      try:
         return self.dataStack.pop()
      except IndexError:
         raise IndexError(f'DS: {_HL_DS_EMPTY}')

   def doDS(self, x):
      '''zapise prvok na vrch zasobnika dataStack'''
      self.dataStack.append(str(x))

   def zHS(self):
      '''vyberie vrchny prvok zo zasobnika helpStack'''
      try:
         return self.helpStack.pop()
      except IndexError:
         raise IndexError(f'HS: {_HL_HS_EMPTY}')

   def doHS(self, x):
      '''zapise prvok na vrch zasobnika helpStack'''
      self.helpStack.append(str(x))

   # ================= manipulacia so zasobnikom =================

   def mov(self):
      '''presunie prvok z dataStack do helpStack'''
      self.doHS(self.zDS())

   def rem(self):
      '''presunie prvok z helpStack do dataStack'''
      self.doDS(self.zHS())

   def dup(self):
      '''zduplikuje vrchny prvok'''
      a = self.zDS()
      self.doDS(a)
      self.doDS(a)

   def swap(self):
      '''vymeni dva vrchne prvky'''
      a = self.zDS()
      b = self.zDS()
      self.doDS(a)
      self.doDS(b)

   def drop(self):
      '''vymaze vrchny prvok'''
      self.zDS()

   def over(self):
      '''na vrch skopiruje druhy prvok od vrchu'''
      a = self.zDS()
      b = self.zDS()
      self.doDS(b)
      self.doDS(a)
      self.doDS(b)

   def wrap(self):
      '''vlozi vrchny prvok do zatvoriek'''
      a = self.zDS()
      self.doDS(f'[{a}]')

   def i(self):
      '''vykona vrchny prvok'''
      self.parse(self.zDS())

   def sc(self):
      '''vyberie prvky a, b, c, d a vlozi ich v poradi [[d] c], vykona a, vlozi d, vykona b'''
      a = self.zDS()
      b = self.zDS()
      c = self.zDS()
      d = self.zDS()
      self.doDS(f'[{d}] {c}')
      self.parse(a)
      self.doDS(d)
      self.parse(b)

   def j(self):
      '''vyberie prvky a, b, c, d a vlozi ich v poradi [[c] [d] a][b] a vykona prvok a'''
      a = self.zDS()
      b = self.zDS()
      c = self.zDS()
      d = self.zDS()
      self.doDS(f'[{c}] [{d}] {a}')
      self.doDS(b)
      self.parse(a)

   def jc(self):
      '''vyberie prvky a, b, c, d, e a vlozi ich v poradi [[d] a [e] b][c] a vykona prvok b'''
      a = self.zDS()
      b = self.zDS()
      c = self.zDS()
      d = self.zDS()
      e = self.zDS()
      self.doDS(f'[{d}] {a} [{e}] {b}')
      self.doDS(c)
      self.parse(b)

   def cons(self):
      '''pripoji druhy prvok pred prvy'''
      a = self.zDS()
      b = self.zDS()
      self.doDS(f'{b} {a}')

   def uncons(self):
      '''rozdeli prvok na prvu cast a zvysok'''
      a = self.zDS()
      self.doDS(a)
      self.first()
      self.doDS(a)
      self.rest()

   def first(self):
      '''vrati prvu cast listu'''
      a = self.zDS()
      for token in vratToken(a):
         self.doDS(token)
         break

   def last(self):
      '''vrati poslednu cast listu'''
      a = self.zDS()
      token = None
      for token in vratToken(a):
         pass
      if token is None:
         raise IndexError(f'last: {_HL_DS_EMPTY}')
      self.doDS(token)

   def rest(self):
      '''vrati vsetko okrem prvej casti listu'''
      a = self.zDS()
      vysledok = [token for token in vratToken(a)]
      del vysledok[0]
      self.doDS(' '.join(vysledok))

   def split(self):
      '''rozdeli vrchny prvok na samostatne prvky'''
      for token in vratToken(self.zDS()):
         self.doDS(token)

   def grup(self):
      '''spoji vsetky prvky v zasobniku do sekvencie'''
      a = ' '.join(self.dataStack)
      self.cleard()
      self.doDS(a)

   def flat(self):
      '''odstrani vsetky zatvorky vo vrchnom prvku'''
      a = self.zDS()
      self.doDS(a.replace('[', ' ').replace(']', ' ').strip())

   def cat(self):
      '''pripoji druhy prvok pred prvy bez medzery'''
      a = self.zDS()
      b = self.zDS()
      self.doDS(b + a)

   def len_(self):
      '''zisti dlzku najvyssieho prvku'''
      a = self.zDS()
      self.doDS(len(list(vratToken(a))))

   def reverse(self):
      '''prevrati postupnost v najvyssom prvku'''
      a = self.zDS()
      self.doDS(' '.join(reversed(list(vratToken(a)))))

   # ================= aritmetika =================

   def add(self):
      '''scita dva vrchne prvky'''
      a = _toDecimal(self.zDS(), 'add')
      b = _toDecimal(self.zDS(), 'add')
      self.doDS(b + a)

   def sub(self):
      '''odcita vrchny prvok od spodneho'''
      a = _toDecimal(self.zDS(), 'sub')
      b = _toDecimal(self.zDS(), 'sub')
      self.doDS(b - a)

   def inc(self):
      '''zvysi vrchny prvok o 1'''
      self.doDS(_toDecimal(self.zDS(), 'inc') + 1)

   def dec(self):
      '''znizi vrchny prvok o 1'''
      self.doDS(_toDecimal(self.zDS(), 'dec') - 1)

   def mul(self):
      '''vynasobi dva vrchne prvky'''
      a = _toDecimal(self.zDS(), 'mul')
      b = _toDecimal(self.zDS(), 'mul')
      self.doDS(b * a)

   def exp(self):
      '''umocni spodny prvok na vrchny'''
      a = _toDecimal(self.zDS(), 'exp')
      b = _toDecimal(self.zDS(), 'exp')
      self.doDS(b ** a)

   def div(self):
      '''vydeli spodny prvok vrchnym'''
      a = _toDecimal(self.zDS(), 'div')
      b = _toDecimal(self.zDS(), 'div')
      self.doDS(b / a)

   def divint(self):
      '''celociselne vydeli spodny prvok vrchnym'''
      a = _toDecimal(self.zDS(), 'divint')
      b = _toDecimal(self.zDS(), 'divint')
      self.doDS(b // a)

   def mod(self):
      '''vrati zostatok po celociselnom vydeleni spodneho prvku vrchnym'''
      a = _toDecimal(self.zDS(), 'mod')
      b = _toDecimal(self.zDS(), 'mod')
      self.doDS(b % a)

   def divmod_(self):
      '''vrati vysledok a zostatok po celociselnom vydeleni spodneho prvku vrchnym'''
      a = _toDecimal(self.zDS(), 'divmod')
      b = _toDecimal(self.zDS(), 'divmod')
      self.doDS(b // a)
      self.doDS(b % a)

   def min_(self):
      '''minimum dvoch prvkov'''
      a = _toDecimal(self.zDS(), 'min')
      b = _toDecimal(self.zDS(), 'min')
      self.doDS(min(a, b))

   def max_(self):
      '''maximum dvoch prvkov'''
      a = _toDecimal(self.zDS(), 'max')
      b = _toDecimal(self.zDS(), 'max')
      self.doDS(max(a, b))

   def abs_(self):
      '''absolutna hodnota prvku'''
      self.doDS(abs(_toDecimal(self.zDS(), 'abs')))

   def sign(self):
      '''znamienko prvku'''
      a = _toDecimal(self.zDS(), 'sign')
      self.doDS((a >= 0) - (a < 0))

   # ================= typova kontrola =================

   def isnum(self):
      '''vrati True ak je vrchny prvok cislo'''
      a = self.zDS()
      try:
         decimal.Decimal(a)
         self.doDS(True)
      except decimal.InvalidOperation:
         self.doDS(False)

   def isbool(self):
      '''vrati True ak je vrchny prvok bool'''
      a = self.zDS()
      self.doDS(a in ('True', 'False'))

   # ================= logika =================

   def and_(self):
      '''logicky sucin'''
      a = _toBool(self.zDS(), 'and')
      b = _toBool(self.zDS(), 'and')
      self.doDS(a and b)

   def or_(self):
      '''logicky sucet'''
      a = _toBool(self.zDS(), 'or')
      b = _toBool(self.zDS(), 'or')
      self.doDS(a or b)

   def xor_(self):
      '''logicky exkluzivny sucet'''
      a = _toBool(self.zDS(), 'xor')
      b = _toBool(self.zDS(), 'xor')
      self.doDS(a ^ b)

   def not_(self):
      '''logicka negacia'''
      self.doDS(not _toBool(self.zDS(), 'not'))

   # ================= porovnanie =================

   def rovne(self):
      '''vrati True ak su vrchne dva prvky rovne'''
      a = _toDecimal(self.zDS(), '=')
      b = _toDecimal(self.zDS(), '=')
      self.doDS(a == b)

   def nerovne(self):
      '''vrati true ak su vrchne dva prvky nerovne'''
      a = _toDecimal(self.zDS(), '!=')
      b = _toDecimal(self.zDS(), '!=')
      self.doDS(a != b)

   def vacsie(self):
      '''vrati true ak spodny prvok je vacsi ako vrchny'''
      a = _toDecimal(self.zDS(), '>')
      b = _toDecimal(self.zDS(), '>')
      self.doDS(b > a)

   def mensie(self):
      '''vrati true ak spodny prvok je mensi ako vrchny'''
      a = _toDecimal(self.zDS(), '<')
      b = _toDecimal(self.zDS(), '<')
      self.doDS(b < a)

   def vacsierovne(self):
      '''vrati true ak spodny prvok je vacsi alebo rovny ako vrchny'''
      a = _toDecimal(self.zDS(), '>=')
      b = _toDecimal(self.zDS(), '>=')
      self.doDS(b >= a)

   def mensierovne(self):
      '''vrati true ak spodny prvok je mensi alebo rovny ako vrchny'''
      a = _toDecimal(self.zDS(), '<=')
      b = _toDecimal(self.zDS(), '<=')
      self.doDS(b <= a)

   # ================= riadenie toku =================

   def if_(self):
      '''porovna piaty a stvrty prvok a ak je piaty mensi vykona treti prvok, ak su rovnake vykona druhy prvok a ak je piaty vacsi vykona prvy prvok'''
      a = self.zDS()
      b = self.zDS()
      c = self.zDS()
      d = _toDecimal(self.zDS(), 'if')
      e = _toDecimal(self.zDS(), 'if')
      if e > d:
         self.parse(a)
      elif e == d:
         self.parse(b)
      elif e < d:
         self.parse(c)

   def ift(self):
      '''ak je druhy prvok pravdivy vykona prvy prvok'''
      a = self.zDS()
      if self.zDS() == 'True':
         self.parse(a)

   def ifte(self):
      '''ak je treti prvok pravdivy vykona druhy prvok inak vykona prvy prvok'''
      a = self.zDS()
      b = self.zDS()
      if self.zDS() == 'True':
         self.parse(b)
      else:
         self.parse(a)

   def while_(self):
      '''ak je druhy prvok pravdivy vykonava prvy prvok'''
      a = self.zDS()
      b = self.zDS()
      while True:
         self.parse(b)
         if self.zDS() == 'True':
            self.parse(a)
         else:
            break

   def times(self):
      '''vykona prvy prvok dany pocet krat'''
      try:
         b = int(self.zDS())
         a = self.zDS()
      except ValueError:
         raise ValueError(f'times: {_HL_BAD_FORMAT}')
      for _ in range(b):
         self.parse(a)

   def for_(self):
      '''cyklus for od cisla v tretom prvku po cislo v druhom prvku s vykonanim prveho prvku'''
      a = self.zDS()
      try:
         b = int(self.zDS())
         c = int(self.zDS())
      except ValueError:
         raise ValueError(f'for: {_HL_BAD_FORMAT}')
      if b > c:
         for n in range(c, b + 1):
            self.doDS(n)
            self.parse(a)
      elif b < c:
         for n in range(c, b - 1, -1):
            self.doDS(n)
            self.parse(a)

   def fors(self):
      '''cyklus for od cisla v stvrtom prvku po cislo v tretom prvku s krokom v druhom prvku s vykonanim prveho prvku'''
      a = self.zDS()
      try:
         b = int(self.zDS())
         c = int(self.zDS())
         d = int(self.zDS())
      except ValueError:
         raise ValueError(f'fors: {_HL_BAD_FORMAT}')
      if c > d:
         for n in range(d, c + 1, b):
            self.doDS(n)
            self.parse(a)
      elif c < d:
         for n in range(d, c - 1, b):
            self.doDS(n)
            self.parse(a)

   # ================= vyssia funkcionalita =================

   def list_(self):
      '''vytvori postupnost cisel od b po a'''
      try:
         a = int(self.zDS())
         b = int(self.zDS())
      except ValueError:
         raise ValueError(f'list: {_HL_BAD_FORMAT}')
      self.doDS(' '.join(str(n) for n in range(b, a + 1)))

   def infra(self):
      '''vykona prvok a na prvku b, ktory berie ako zasobnik'''
      a = self.zDS()
      b = self.zDS()
      self.grup()
      c = self.zDS()
      self.doDS(b)
      self.split()
      self.parse(a)
      self.grup()
      d = self.zDS()
      self.doDS(c)
      self.split()
      self.doDS(d)

   def map_(self):
      '''aplikuje funkciu v a na vsetky prvky v b'''
      a = self.zDS()
      b = self.zDS()
      vysledok = []
      for token in vratToken(b):
         self.doDS(token)
         self.parse(a)
         vysledok.append(self.zDS())
      self.doDS(' '.join(vysledok))

   def foldl(self):
      '''aplikuje funkciu v a na prvky v c postupne z lava, zaciatocna hodnota je v b'''
      a = self.zDS()
      b = self.zDS()
      c = self.zDS()
      self.doDS(b)
      for token in vratToken(c):
         self.doDS(token)
         self.parse(a)

   def foldr(self):
      '''aplikuje funkciu v a na prvky v c postupne z prava, zaciatocna hodnota je v b'''
      a = self.zDS()
      b = self.zDS()
      self.reverse()
      c = self.zDS()
      self.doDS(b)
      for token in vratToken(c):
         self.doDS(token)
         self.parse(a)

   def filter_(self):
      '''vytvori postupnost z prvkov v b ak splnaju podmienku v a'''
      a = self.zDS()
      b = self.zDS()
      vysledok = []
      for token in vratToken(b):
         self.doDS(token)
         self.parse(a)
         if self.zDS() == 'True':
            vysledok.append(token)
      self.doDS(' '.join(vysledok))

   # ================= moduly a slovniky =================

   def import_(self):
      '''importuje prikazy z externeho suboru'''
      a = self.zDS()
      modulOld = self.modul
      self.modul = a
      subor = os.path.join(os.path.abspath(os.path.dirname(__file__)), f'{a}.cmr')
      try:
         with open(subor, encoding='utf-8') as s:
            source = s.read()
      except IOError:
         raise IOError(f'import: {_HL_FILE_NOT_FOUND}')
      if source:
         self.parse(source)
      self.modul = modulOld

   def reload_(self):
      '''vymaze vsetky funkcie importovaneho modulu a importuje ho znovu'''
      a = self.zDS()
      try:
         del self.userDictionary[a]
         self.doDS(a)
         self.import_()
      except KeyError:
         raise KeyError(f'reload: {_HL_MODULE_NOT_FOUND}')

   def define(self):
      '''zadefinuje novu funkciu v userDictionary alebo funkciu vymaze'''
      a = self.zDS()
      b = self.zDS()
      if b:
         if self.modul in self.userDictionary and a in self.userDictionary[self.modul]:
            self.userDictionary[self.modul][a].append(b)
         else:
            if self.modul not in self.userDictionary:
               self.userDictionary[self.modul] = {}
            self.userDictionary[self.modul][a] = [b]
      else:
         if self.modul in self.userDictionary and a in self.userDictionary[self.modul]:
            if len(self.userDictionary[self.modul][a]) > 1:
               del self.userDictionary[self.modul][a][-1]
            else:
               del self.userDictionary[self.modul][a]

   def show(self):
      '''vrati vnutro funkcie v userDictionary'''
      a = self.zDS()
      try:
         module, a = a.split('.')
      except ValueError:
         module = 'this'
      if module in self.userDictionary and a in self.userDictionary[module]:
         self.doDS(self.userDictionary[module][a][-1])
      elif a in self._sysDictionary:
         self.doDS(self._sysDictionary[a])

   def exist(self):
      '''zisti, ci funkcia s danym menom existuje v nejakom slovniku'''
      a = self.zDS()
      self.doDS(a in self.userDictionary or a in self._sysDictionary or a in self._coreDictionary)

   # ================= stav zasobnika =================

   def emptyd(self):
      '''zisti, ci je dataStack prazdny'''
      self.doDS(not self.dataStack)

   def emptyh(self):
      '''zisti, ci je helpStack prazdny'''
      self.doDS(not self.helpStack)

   def cleard(self):
      '''vymaze dataStack'''
      self.dataStack.clear()

   def clearh(self):
      '''vymaze helpStack'''
      self.helpStack.clear()

   def del_(self):
      '''reinicializuje uzivatelsky slovnik'''
      self.userDictionary.clear()
      self.userDictionary.update(copy.deepcopy(self._userDictionary_orig))

   def reset(self):
      '''uvedie program do pociatocneho stavu'''
      self.cleard()
      self.clearh()
      self.del_()

   def height(self):
      '''zisti hlbku zasobnika dataStack'''
      self.doDS(len(self.dataStack))

   def trace(self):
      '''zapne debug výpis zásobníka'''
      self.debug = True

   def notrace(self):
      '''vypne debug výpis zásobníka'''
      self.debug = False

   # ================= vstup/vystup =================

   def print_(self):
      '''vypise vrchny prvok v zasobniku dataStack na obrazovku bez noveho riadku'''
      print(self.zDS(), end='')

   def println(self):
      '''vypise vrchny prvok v zasobniku dataStack na obrazovku s novym riadkom'''
      print(self.zDS())

   def read(self):
      '''nacita prvok z klavesnice'''
      self.doDS(input(self.zDS()))

   # ================= parser =================

   def parse(self, tokens):
      '''vykona program v retazci'''
      if isinstance(tokens, str):
         token_list = vratToken(tokens)
      else:
         token_list = tokens

      for token in token_list:
         self.step_count += 1
         bodky = '.' * self.level
         sipky = '>' * self.level
         ssipky = '<' * self.level
         zarovnanie = max(0, 15 - self.level)
         if token.startswith('[') and token.endswith(']'): #je token v zatvorkach?
            self.doDS(token[1:-1])
         else:
            modulOld = self.modul
            try:
               modulNew, tokenNew = token.split('.')
               decimal.Decimal(token) # ak je to cislo, nevykonaj split
            except decimal.InvalidOperation:
               self.modul, token = modulNew, tokenNew
            except ValueError:
               pass

            if self.modul in self.userDictionary and token in self.userDictionary[self.modul]:
               if self.debug:
                  print(f'{GRAY}{self.step_count:5d} | {RESET}{BLUE}{sipky}{token:{zarovnanie}}{RESET}')
               self.level += 1
               self.parse(self.userDictionary[self.modul][token][-1])
               self.level -= 1
               if self.debug:
                  print(f'{GRAY}{self.step_count:5d} | {RESET}{BLUE}{ssipky}{token:{zarovnanie}}{RESET}')
            elif token in self._sysDictionary:
               if self.debug:
                  print(f'{GRAY}{self.step_count:5d} | {RESET}{BLUE}{sipky}{token:{zarovnanie}}{RESET}')
               self.level += 1
               self.parse(self._sysDictionary[token])
               self.level -= 1
               if self.debug:
                  print(f'{GRAY}{self.step_count:5d} | {RESET}{BLUE}{ssipky}{token:{zarovnanie}}{RESET}')
            elif token in self._coreDictionary:
               if self.debug and token == 'i':
                  print(f'{GRAY}{self.step_count:5d} | {RESET}{BLUE}{sipky}{token:{zarovnanie}}{RESET}')
               self._coreDictionary[token]()
            else:
               self.doDS(token)
            self.modul = modulOld

         if self.debug:
            print(f'{GRAY}{self.step_count:5d} | {RESET}{BLUE}{bodky}{token:{zarovnanie}}{RESET} {GREEN}DS: {self.dataStack}{RESET} {ORANGE}HS: {self.helpStack}{RESET}')

   def run(self, subor, debug=False):
      '''spusti program'''
      self.debug = debug
      self.step_count = 0
      if not subor:
         print('Nebol zadaný vstupný súbor s programom alebo program.')
         return
      try:
         with open(subor, encoding='utf-8') as s:
            source = s.read()
      except IOError:
         source = subor
      if source:
         self.parse(source)

   def status(self):
      '''vypise dataStack a helpStack po skonceni programu'''
      print('dataStack:', self.dataStack)
      print('helpStack:', self.helpStack)


def demo():
   '''demo funkcia programu'''
   interp = Interpreter()
   interp.run('Documents/zdrojaky/python/prog.cmr')
   interp.status()

if __name__ == '__main__':
   demo()
