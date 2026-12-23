function setup_(){
 const book=SpreadsheetApp.getActiveSpreadsheet(),p=PropertiesService.getScriptProperties();
 let sh=book.getSheetByName('Милая TG');
 if(!sh){sh=book.insertSheet('Милая TG');sh.appendRow(['Заявка','Создана','Источник','Статус','Окошко','Версия']);sh.setFrozenRows(1);sh.getRange('A1:F1').setBackground('#772440').setFontColor('#ffffff');sh.setColumnWidths(1,6,175)}
 const key=p.getProperty('key')||Utilities.getUuid()+Utilities.getUuid();p.setProperties({book:book.getId(),key:key});
 SpreadsheetApp.getUi().alert('Ключ синхронизации, не передавай его другим людям.\n'+key)
}
function doPost(e){
 const p=PropertiesService.getScriptProperties(),v=JSON.parse(e.postData.contents),lock=LockService.getScriptLock();
 if(!p.getProperty('key')||p.getProperty('key')!==v.secret||!Array.isArray(v.values)||v.values.length!==6)return ContentService.createTextOutput('{}');
 lock.waitLock(10000);
 try{
 const sh=SpreadsheetApp.openById(p.getProperty('book')).getSheetByName('Милая TG'),rows=sh.getDataRange().getValues(),i=rows.findIndex(r=>String(r[0])===String(v.values[0]));
 if(i<0)sh.appendRow(v.values);else if(rows[i][5]<=v.values[5])sh.getRange(i+1,1,1,6).setValues([v.values]);
 SpreadsheetApp.flush();return ContentService.createTextOutput('{"ok":true}')
 }finally{lock.releaseLock()}
}
