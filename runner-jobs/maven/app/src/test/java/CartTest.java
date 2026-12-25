import static org.junit.Assert.assertEquals;
import org.junit.Test;

public class CartTest {
    @Test public void combineUnits() {
        assertEquals(990, Cart.total(4, 7));
    }
}
