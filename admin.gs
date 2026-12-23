// Панель открывается из меню связанной Google-таблицы.
function adminData(day) {
  if (!validDate(day)) throw Error('Некорректная дата.');
  return withLock(()=>{
    const now = Date.now();
    const entries = records(sheet()).filter(r=>r.day===day && active(r,now))
      .sort((a,b)=>a.time.localeCompare(b.time));
    return {masters:Object.keys(SCHEDULE), entries};
  });
}
function adminChange(action, data) {
  if (!data) throw Error('Нет данных.');
  return withLock(()=>{
    const tab = sheet(), all = records(tab), now = Date.now();
    if (action === 'block') {
      const {master,day,start,end} = data;
      if (!SCHEDULE[master] || !validDate(day) || !validTime(start) || !validTime(end))
        throw Error('Проверьте дату и время.');
      const length = mins(end)-mins(start);
      if (length < 15 || mins(start)%15 || mins(end)%15) throw Error('Выберите интервал с шагом 15 минут.');
      const today = Utilities.formatDate(new Date(),ZONE,'yyyy-MM-dd');
      if (day < today) throw Error('Нельзя закрыть прошедшую дату.');
      if (all.some(r=>active(r,now) && overlaps(r,master,day,mins(start),length)))
        throw Error('Этот интервал уже занят.');
      append(tab,master,day,start,length,'blocked','');
    } else {
      const row = all.find(r=>r.reference===data.reference);
      if (!row || !active(row,now)) throw Error('Заявка уже не активна. Обновите список.');
      let status;
      if (action === 'confirm' && row.status === 'pending') status = 'confirmed';
      else if (action === 'cancel') status = 'cancelled';
      else throw Error('Действие недоступно.');
      const values = tab.getRange(2,1,Math.max(1,tab.getLastRow()-1),1).getValues();
      const index = values.findIndex(v=>String(v[0])===row.reference);
      if (index < 0) throw Error('Запись не найдена.');
      tab.getRange(index+2,6).setValue(status);
      SpreadsheetApp.flush();
    }
    return {ok:true};
  });
}
