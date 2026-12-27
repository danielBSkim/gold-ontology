from lib import *
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.formatting.rule import CellIsRule
T=pd.read_pickle('T.pkl').sort_values('time').reset_index(drop=True)
print('held >4 nights',((T.exit_time.dt.normalize()-T.time.dt.normalize()).dt.days>4).sum())
wb=Workbook();ws=wb.active;ws.title='Trades'
h=['No.','Market','Direction','Opened','Closed','Hours held','Units','First entry price','Exit price','Result (R, after costs)','Best open profit (R, approx.)','Exit by','Unit 2 price','Unit 3 price','Unit 4 price']
ws.append(h);ex={'stop':'first stop','trailing stop':'trailing stop','stop (same minute)':'first stop, same minute'}
for i,t in T.iterrows():
    p=[a[1] for a in t.fills]+[None]*4
    dp=2 if t.market!='brent' else 3
    ws.append([i+1,NAME[t.market],'Buy' if t.direction==1 else 'Sell',t.time.to_pydatetime(),t.exit_time.to_pydatetime(),round(t.hours,1),t.units,round(t.entry,dp),round(t.exit,dp),round(t.r_net,5),round(t.peak,1),ex[t.exit_reason]]+[None if x is None else round(x,dp) for x in p[1:4]])
for c in ws[1]: c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='1F4E79');c.alignment=Alignment(wrap_text=True,vertical='center')
ws.row_dimensions[1].height=34
for c,w in zip('ABCDEFGHIJKLMNO',[7,10,10,17,17,9,7,13,13,13,15,22,13,13,13]): ws.column_dimensions[c].width=w
n=len(T)+1
for row in ws.iter_rows(min_row=2,min_col=4,max_col=5):
    for c in row: c.number_format='dd mmm yyyy hh:mm'
for col,f in(('H','#,##0.00'),('I','#,##0.00'),('J','+0.00;-0.00;0.00'),('K','0.0'),('M','#,##0.00'),('N','#,##0.00'),('O','#,##0.00')):
    for c in ws[col][1:]: c.number_format=f
ws.conditional_formatting.add(f'J2:J{n}',CellIsRule(operator='greaterThan',formula=['0'],font=Font(color='1A5FB0',bold=True)))
ws.conditional_formatting.add(f'J2:J{n}',CellIsRule(operator='lessThan',formula=['0'],font=Font(color='B4450F')))
ws.freeze_panes='D2';ws.auto_filter.ref=f'A1:O{n}'
s=wb.create_sheet('Totals')
s.append(['Year','Market','Trades','Won','Win rate','Total R','Average R'])
r=2
for y in range(2023,2027):
    for m in NAME.values():
        q=f'Trades!$B$2:$B${n},B{r},Trades!$D$2:$D${n},">="&DATE(A{r},1,1),Trades!$D$2:$D${n},"<"&DATE(A{r}+1,1,1)'
        s.append([y,m,f'=COUNTIFS({q})',f'=COUNTIFS({q},Trades!$J$2:$J${n},">0")',f'=D{r}/C{r}',f'=SUMIFS(Trades!$J$2:$J${n},{q})',f'=F{r}/C{r}']);r+=1
s.append(['All','All',f'=SUM(C2:C{r-1})',f'=SUM(D2:D{r-1})',f'=D{r}/C{r}',f'=SUM(F2:F{r-1})',f'=F{r}/C{r}'])
for c in s[1]+s[r]: c.font=Font(bold=True)
for q in range(2,r+1): s[f'E{q}'].number_format='0%';s[f'F{q}'].number_format='+0.0;-0.0';s[f'G{q}'].number_format='+0.00;-0.00'
for c in 'ABCDEFG': s.column_dimensions[c].width=11
g=wb.create_sheet('Notes')
for x in ['Backtest of the 55-hour Turtle system on IC Markets prices, trades opened 1 January 2023 to 19 December 2026.','This is a simulation, not real trades.','Times are broker server time, the same as on your MT5 charts.','R: the money one unit loses if its first stop is hit. A full position is 4 units.','Results are after spread, commission and overnight fees. The overnight fee code counts at most four nights a trade.','Best open profit is rebuilt from hourly candles, so it is approximate.','Contains broker prices: keep this file off GitHub.']: g.append([x])
g.column_dimensions['A'].width=110
import os;os.makedirs('/mnt/project-files/turtle-55h-study',exist_ok=True)
wb.save('/tmp/t.xlsx')
