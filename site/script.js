// Liga os botões de download direto ao instalador da versão mais nova (lida da página de versões do GitHub).
// Sem internet ou se o GitHub não responder, os botões continuam levando à página de versões.
(function () {
  var API = 'https://api.github.com/repos/zac098/prototype/releases/latest';

  function megabytes(bytes) {
    return Math.round(bytes / (1024 * 1024)) + ' MB';
  }

  fetch(API, { headers: { Accept: 'application/vnd.github+json' } })
    .then(function (response) { return response.ok ? response.json() : null; })
    .then(function (release) {
      if (!release || !release.tag_name) return;
      var version = release.tag_name.replace(/^v/, '');
      var assets = release.assets || [];
      var setup = assets.find(function (a) { return /^RDF_Setup_.*\.exe$/i.test(a.name); });
      var portable = assets.find(function (a) { return /^RDF_portatil_.*\.exe$/i.test(a.name); });
      if (setup) {
        document.querySelectorAll('.download-link').forEach(function (link) {
          link.href = setup.browser_download_url;
        });
        var size = document.querySelector('[data-size]');
        if (size) size.textContent = 'Instalador para Windows · ' + megabytes(setup.size) + ' · não pede administrador · atualiza sozinho';
      }
      if (portable) {
        document.querySelectorAll('.portable-link').forEach(function (link) {
          link.href = portable.browser_download_url;
        });
      }
      document.querySelectorAll('[data-version]').forEach(function (el) { el.textContent = 'v' + version; });
      var footer = document.querySelector('[data-version-footer]');
      if (footer) footer.textContent = 'versão ' + version;
    })
    .catch(function () { /* fica o link para a página de versões */ });
})();
