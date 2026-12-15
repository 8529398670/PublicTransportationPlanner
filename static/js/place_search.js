// The "Address search" card on the Account screen (/account/place-search):
// whether this person's place searches ask Google or OpenStreetMap. Google
// needs a key (theirs or the owner's shared one); without one, searches use
// OpenStreetMap whatever is chosen here.
const PlaceSearch = {
  async init( me ) {
    if ( me.scope === "c" ) return;
    const select = Dom.get( "place-search-source" );
    select.addEventListener( "change" , () => this.change( select.value ) );
    // A Google key added or removed changes which one is in use.
    document.addEventListener( "engines-changed" , () => this.load() );
    await this.load();
  },

  async load() {
    try {
      this.render( await Api.request( "/api/account/place-search" ) );
      Dom.show( Dom.get( "place-search-card" ) , true );
    } catch ( error ) {
      App.showError( error.message );
    }
  },

  render( reply ) {
    this.source = reply.source;
    Dom.get( "place-search-source" ).value = reply.source;
    Dom.show( Dom.get( "place-search-no-key" ) , reply.source === "google" && reply.using !== "google" );
  },

  async change( wanted ) {
    const before = this.source;
    const save = ( source ) => async () => this.render( await Api.post( "/api/account/place-search" , { source: source } ) );
    try {
      await Undo.run( { label: I18n.get( "settings.place_search_undo" ) , do: save( wanted ) , undo: save( before ) } );
    } catch ( error ) {
      Dom.get( "place-search-source" ).value = before;
      App.showError( error.message );
    }
  },
};
