const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

// 出力先ディレクトリの準備
const outDir = path.join(__dirname, '../../data/license');
if (!fs.existsSync(outDir)) {
  fs.mkdirSync(outDir, { recursive: true });
}

// ==========================================
// 1. Node.js ライセンスの抽出とクリーンアップ
// ==========================================
console.log('Node.jsのライセンス情報を抽出しています...');
try {
  // ツールを実行して結果をメモリ上で受け取る
  const nodeOutput = execSync('npx license-checker-rseidelsohn --json --direct', { encoding: 'utf-8' });
  const nodeLicenses = JSON.parse(nodeOutput);
  const nodeResult = {};

  for (const [pkgName, info] of Object.entries(nodeLicenses)) {
    let licenseText = 'ライセンス条文が見つかりませんでした。';
    
    // パスが存在していれば、削除する前に中身を読み取って保持する
    if (info.licenseFile && fs.existsSync(info.licenseFile)) {
      try {
        licenseText = fs.readFileSync(info.licenseFile, 'utf-8');
      } catch (e) {
        // 読み込み失敗時は無視
      }
    }

    // ★ ここで環境依存のローカルパス情報をJSONから削除
    delete info.path;
    delete info.licenseFile;

    nodeResult[pkgName] = {
      ...info,
      licenseText: licenseText
    };
  }
  
  const outPathNode = path.join(outDir, 'node-licenses.json');
  fs.writeFileSync(outPathNode, JSON.stringify(nodeResult, null, 2));
  console.log(`✅ Node.js: ${Object.keys(nodeResult).length}件出力しました。`);
} catch (error) {
  console.error('❌ Node.js抽出エラー:', error.message);
}

// ==========================================
// 2. Python ライセンスの抽出とクリーンアップ
// ==========================================
console.log('\nPythonのライセンス情報を抽出しています...');
try {
  // バックエンド側でpip-licensesを実行し、結果をファイルではなくメモリ上で受け取る
  const pyOutput = execSync('pip-licenses --format=json --with-urls --with-license-file', { 
    cwd: path.join(__dirname, '../../backend'),
    encoding: 'utf-8' 
  });
  
  const pyLicenses = JSON.parse(pyOutput);
  
  const pyResult = pyLicenses.map(pkg => {
    // ★ ここで環境依存のローカルパス情報（LicenseFile, NoticeFile）を削除
    delete pkg.LicenseFile;
    delete pkg.NoticeFile;
    return pkg;
  });

  const outPathPy = path.join(outDir, 'python-licenses.json');
  fs.writeFileSync(outPathPy, JSON.stringify(pyResult, null, 2));
  console.log(`✅ Python: ${pyResult.length}件出力しました。`);
} catch (error) {
  console.error('❌ Python抽出エラー:', error.message);
}

console.log('\n🎉 すべての処理が完了しました！');

